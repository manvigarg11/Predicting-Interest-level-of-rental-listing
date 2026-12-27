"""Train and evaluate RentIQ from the original rental CSV, then save a local bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "House_Rent_Dataset.csv"
ARTIFACT_DIR = ROOT / "backend" / "artifacts"
SEED = 42
NUMERIC = ["BHK", "Size", "Bathroom"]
CATEGORICAL = ["City", "Furnishing Status", "Area Locality"]
FEATURES = NUMERIC + CATEGORICAL
TARGET = "Rent"


def load_data(path: Path) -> tuple[pd.DataFrame, int]:
    source = pd.read_csv(path)
    required = FEATURES + [TARGET, "Posted On"]
    if not set(required).issubset(source.columns):
        raise ValueError(f"Missing columns: {set(required) - set(source.columns)}")
    cleaned = source[required].copy()
    for col in NUMERIC + [TARGET]:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
    for col in CATEGORICAL:
        cleaned[col] = cleaned[col].astype("string").str.strip()
    cleaned["Posted On"] = pd.to_datetime(cleaned["Posted On"], errors="coerce")
    cleaned = cleaned.dropna(subset=FEATURES + [TARGET])
    cleaned = cleaned[(cleaned[NUMERIC + [TARGET]] > 0).all(axis=1)]
    cleaned = cleaned[np.isfinite(cleaned[NUMERIC + [TARGET]]).all(axis=1)]
    cleaned = cleaned[(cleaned[CATEGORICAL] != "").all(axis=1)]
    # Remove duplicate modeling records, even if the listing date differs.
    cleaned = cleaned.drop_duplicates(subset=FEATURES + [TARGET]).reset_index(drop=True)
    if len(cleaned) < 30:
        raise ValueError("Not enough valid rental records to train and evaluate.")
    return cleaned, len(source)


def build_models():
    def transformer():
        return ColumnTransformer([
            ("numeric", StandardScaler(), NUMERIC),
            ("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL[:2]),
            ("locality", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=5),
             ["Area Locality"]),
        ])

    def log_model(regressor):
        return TransformedTargetRegressor(
            regressor=make_pipeline(transformer(), regressor),
            func=np.log1p, inverse_func=np.expm1,
        )

    return {
        "Median baseline": DummyRegressor(strategy="median"),
        "Ridge regression": log_model(Ridge(alpha=10.0, solver="lsqr")),
        "Random forest": log_model(RandomForestRegressor(
            n_estimators=120, min_samples_leaf=3, max_features=0.8,
            random_state=SEED, n_jobs=2,
        )),
    }


def metrics(y, prediction):
    prediction = np.maximum(np.asarray(prediction), 0)
    return {
        "mae": round(float(mean_absolute_error(y, prediction)), 2),
        "rmse": round(float(np.sqrt(mean_squared_error(y, prediction))), 2),
        "r2": round(float(r2_score(y, prediction)), 4),
    }


def city_stats(data: pd.DataFrame):
    cities = []
    options = {}
    area_counts = {}
    for city, records in data.groupby("City", sort=True):
        city = str(city)
        localities = records.groupby("Area Locality")["Rent"].agg(["size", "median"])
        options[city] = [str(i) for i in localities.index]
        area_counts[city] = {
            str(i): {"count": int(row["size"]), "median": float(row["median"])}
            for i, row in localities.iterrows()
        }
        cities.append({
            "city": city, "count": len(records),
            "median_rent": float(records["Rent"].median()),
            "mean_rent": float(records["Rent"].mean()),
        })
    return cities, options, area_counts


def train(dataset: Path = DATASET, output: Path = ARTIFACT_DIR):
    data, source_rows = load_data(dataset)
    X = data[FEATURES].copy()
    y = data[TARGET].astype(float)
    # Distinct target values for the same input must stay in one split too.
    groups = pd.util.hash_pandas_object(X, index=False)
    train_idx, test_idx = next(GroupShuffleSplit(
        n_splits=1, test_size=0.2, random_state=SEED
    ).split(X, y, groups))
    assert set(groups.iloc[train_idx]).isdisjoint(groups.iloc[test_idx])
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y.iloc[train_idx], y.iloc[test_idx]
    train_groups = groups.iloc[train_idx]
    cv = GroupKFold(n_splits=3)
    models = build_models()
    rows = []
    for name, model in models.items():
        scores = -cross_val_score(
            model, X_train, y_train, groups=train_groups, cv=cv,
            scoring="neg_mean_absolute_error", error_score="raise",
        )
        model.fit(X_train, y_train)
        result = {
            "name": name, "cv_mae": round(float(scores.mean()), 2),
            **metrics(y_test, model.predict(X_test)),
        }
        rows.append(result)
        print(name, result, flush=True)
    selected = min(rows, key=lambda row: row["cv_mae"])
    # Refit only after independent holdout evaluation is complete.
    final_model = models[selected["name"]].fit(X, y)
    cities, options, area_counts = city_stats(data)
    dates = data["Posted On"].dropna()
    dataset_sha = hashlib.sha256(dataset.read_bytes()).hexdigest()
    version = f"rentiq-v1-{dataset_sha[:10]}"
    info = {
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "sklearn_version": sklearn.__version__,
        "dataset_sha256": dataset_sha,
        "source_rows": source_rows,
        "rows": len(data),
        "excluded_rows": source_rows - len(data),
        "train_rows": len(train_idx),
        "test_rows": len(test_idx),
        "dataset_start": dates.min().date().isoformat() if len(dates) else None,
        "dataset_end": dates.max().date().isoformat() if len(dates) else None,
        "median_rent": float(y.median()),
        "mean_rent": float(y.mean()),
        "cities": cities,
        "localities": options,
        "locality_stats": area_counts,
        "furnishing": sorted(str(x) for x in data["Furnishing Status"].unique()),
        "bounds": {
            "bhk": [int(X["BHK"].min()), int(X["BHK"].max())],
            "size": [float(X["Size"].min()), float(X["Size"].max())],
            "bathrooms": [int(X["Bathroom"].min()), int(X["Bathroom"].max())],
        },
        "furnishing_counts": [
            {"name": str(k), "count": int(v)}
            for k, v in data["Furnishing Status"].value_counts().items()
        ],
        "bhk_counts": [
            {"name": str(int(k)), "count": int(v)}
            for k, v in data["BHK"].value_counts().sort_index().items()
        ],
        "selected_model": selected["name"],
        "metrics": rows,
    }
    output.mkdir(parents=True, exist_ok=True)
    temp = output / "bundle.tmp"
    joblib.dump({"model": final_model, "info": info}, temp, compress=3)
    temp.replace(output / "bundle.joblib")
    (output / "metrics.json").write_text(
        json.dumps({k: v for k, v in info.items() if k not in {"localities", "locality_stats"}},
                   indent=2, allow_nan=False), encoding="utf-8"
    )
    print(f"Selected {selected['name']} by training CV MAE; saved {output / 'bundle.joblib'}")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--output", type=Path, default=ARTIFACT_DIR)
    args = parser.parse_args()
    train(args.dataset, args.output)
