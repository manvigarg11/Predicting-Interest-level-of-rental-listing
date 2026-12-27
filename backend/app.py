"""FastAPI application for RentIQ. Train the model before starting the API."""
from __future__ import annotations

import csv
import io
import math
import os
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .db import HistoryStore
from .train import ARTIFACT_DIR, FEATURES, ROOT


class PredictionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True, allow_inf_nan=False)
    city: str = Field(min_length=1, max_length=100)
    locality: str = Field(min_length=1, max_length=250)
    furnishing: str = Field(min_length=1, max_length=100)
    bhk: int = Field(gt=0)
    size: float = Field(gt=0)
    bathrooms: int = Field(gt=0)


def create_app(artifact_dir=None, db_path=None, frontend_dist=None):
    api = FastAPI(title="RentIQ", version="1.0.0",
                  description="Residential rent estimates trained on historical 2022 listing data.")
    artifact_dir = Path(artifact_dir or os.environ.get("RENTIQ_ARTIFACT_DIR", ARTIFACT_DIR))
    db_path = Path(db_path or os.environ.get("RENTIQ_DB", ROOT / "backend" / "runtime" / "history.sqlite3"))
    dist = Path(frontend_dist or ROOT / "frontend" / "dist")
    store = HistoryStore(db_path)
    bundle = None
    load_error = None
    path = artifact_dir / "bundle.joblib"
    # Only load a locally trained bundle. Never load the legacy repository pickle.
    if path.exists():
        try:
            candidate = joblib.load(path)
            if candidate["info"]["sklearn_version"] != sklearn.__version__:
                raise ValueError("scikit-learn version differs from training; retrain the bundle")
            bundle = candidate
        except Exception as exc:
            load_error = str(exc)
    else:
        load_error = "Model bundle not found. Run python -m backend.train first."

    def model_bundle():
        if bundle is None:
            raise HTTPException(503, "Prediction model is not ready. Train the model and restart the API.")
        return bundle

    @api.get("/api/health")
    def health():
        return {"status": "ready" if bundle else "model_not_ready",
                "detail": load_error, "version": bundle["info"]["version"] if bundle else None}

    @api.get("/api/overview")
    def overview():
        info = model_bundle()["info"]
        return {k: v for k, v in info.items() if k != "locality_stats"} | {"prediction_count": store.count()}

    @api.post("/api/predict", status_code=201)
    def predict(payload: PredictionInput):
        active = model_bundle()
        info = active["info"]
        if payload.city not in info["localities"]:
            raise HTTPException(422, "Please select a supported city.")
        if payload.locality not in info["localities"][payload.city]:
            raise HTTPException(422, "Please select a locality in the chosen city.")
        if payload.furnishing not in info["furnishing"]:
            raise HTTPException(422, "Please select a supported furnishing status.")
        for key in ("bhk", "size", "bathrooms"):
            low, high = info["bounds"][key]
            if not low <= getattr(payload, key) <= high:
                raise HTTPException(422, f"{key} must be between {low:g} and {high:g}.")
        inputs = payload.model_dump()
        frame = pd.DataFrame([{
            "BHK": payload.bhk, "Size": payload.size, "Bathroom": payload.bathrooms,
            "City": payload.city, "Furnishing Status": payload.furnishing,
            "Area Locality": payload.locality,
        }], columns=FEATURES)
        estimate = max(0.0, float(active["model"].predict(frame)[0]))
        if not math.isfinite(estimate):
            raise HTTPException(500, "The model returned an invalid prediction.")
        estimate = round(estimate, 2)
        city_summary = next(x for x in info["cities"] if x["city"] == payload.city)
        locality_summary = info["locality_stats"][payload.city][payload.locality]
        result = store.insert(inputs, estimate, info["version"])
        return {
            **result,
            "model": info["selected_model"],
            "city_median": city_summary["median_rent"],
            "locality_median": locality_summary["median"],
            "locality_count": locality_summary["count"],
            "holdout_mae": next(x["mae"] for x in info["metrics"] if x["name"] == info["selected_model"]),
            "dataset_start": info["dataset_start"], "dataset_end": info["dataset_end"],
        }

    @api.get("/api/history")
    def history(limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
        return {"items": store.list(limit, offset), "total": store.count()}

    @api.delete("/api/history/{prediction_id}", status_code=204)
    def delete_history(prediction_id: int):
        if not store.delete(prediction_id):
            raise HTTPException(404, "Prediction not found.")
        return Response(status_code=204)

    @api.get("/api/history.csv")
    def export_history():
        columns = ["id", "created_at", "city", "locality", "furnishing", "bhk", "size",
                   "bathrooms", "estimated_rent", "model_version"]
        stream = io.StringIO()
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in store.list(limit=-1):
            # Escape potentially formula-like strings for spreadsheet software.
            writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@", "\t", "\r")) else v
                             for k, v in row.items()})
        return Response(stream.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="rentiq-history.csv"'})

    if dist.is_dir():
        api.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
    else:
        @api.get("/")
        def root():
            return {"message": "RentIQ API. Build frontend with npm run build or start Vite in development.",
                    "docs": "/docs"}
    return api


app = create_app()
