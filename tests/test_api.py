import csv
import io
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app import create_app
from backend.train import ARTIFACT_DIR


class RentIQTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "history.sqlite3"
        self.client = TestClient(create_app(ARTIFACT_DIR, self.db_path))
        self.info = self.client.get("/api/overview").json()
        self.city = "Mumbai"
        self.payload = {
            "city": self.city, "locality": self.info["localities"][self.city][0],
            "furnishing": "Semi-Furnished", "bhk": 2, "size": 1000, "bathrooms": 2,
        }

    def tearDown(self):
        self.client.close()
        self.temp.cleanup()

    def test_health_and_overview(self):
        self.assertEqual(self.client.get("/api/health").json()["status"], "ready")
        self.assertEqual(self.info["source_rows"], 4746)
        self.assertEqual(self.info["rows"], self.info["train_rows"] + self.info["test_rows"])
        self.assertEqual(len(self.info["cities"]), 6)
        self.assertEqual(len(self.info["metrics"]), 3)
        self.assertEqual(self.info["selected_model"],
                         min(self.info["metrics"], key=lambda m: m["cv_mae"])["name"])

    def test_prediction_history_persistence_and_export(self):
        response = self.client.post("/api/predict", json=self.payload)
        self.assertEqual(response.status_code, 201, response.text)
        row = response.json()
        self.assertGreater(row["estimated_rent"], 0)
        self.assertEqual(row["city"], self.city)
        self.assertGreater(row["city_median"], 0)
        self.assertEqual(self.client.get("/api/history").json()["total"], 1)
        with TestClient(create_app(ARTIFACT_DIR, self.db_path)) as restarted:
            self.assertEqual(restarted.get("/api/history").json()["items"][0]["id"], row["id"])
        exported = list(csv.DictReader(io.StringIO(self.client.get("/api/history.csv").text)))
        self.assertEqual(len(exported), 1)
        self.assertEqual(exported[0]["id"], str(row["id"]))
        self.assertEqual(self.client.delete(f"/api/history/{row['id']}").status_code, 204)
        self.assertEqual(self.client.get("/api/history").json()["total"], 0)
        self.assertEqual(self.client.delete(f"/api/history/{row['id']}").status_code, 404)

    def test_invalid_predictions_not_saved(self):
        invalid = [
            {"city": "Unknown City"}, {"locality": "Unknown Location"},
            {"furnishing": "Unknown"}, {"bhk": 0}, {"bhk": 100},
            {"size": -100}, {"size": 9000}, {"size": "1000"},
            {"bathrooms": 11}, {"bhk": True}, {"unexpected": True},
        ]
        for patch in invalid:
            with self.subTest(patch=patch):
                r = self.client.post("/api/predict", json=self.payload | patch)
                self.assertEqual(r.status_code, 422, r.text)
        self.assertEqual(self.client.get("/api/history").json()["total"], 0)

    def test_pagination(self):
        for _ in range(3):
            self.assertEqual(self.client.post("/api/predict", json=self.payload).status_code, 201)
        first = self.client.get("/api/history?limit=2").json()
        second = self.client.get("/api/history?limit=2&offset=2").json()
        self.assertEqual(first["total"], 3)
        self.assertEqual(len(first["items"]), 2)
        self.assertEqual(len(second["items"]), 1)
        self.assertGreater(first["items"][0]["id"], second["items"][0]["id"])

    def test_untrained_model(self):
        with TestClient(create_app(Path(self.temp.name) / "missing", self.db_path)) as client:
            self.assertEqual(client.get("/api/health").json()["status"], "model_not_ready")
            self.assertEqual(client.get("/api/overview").status_code, 503)
            self.assertEqual(client.post("/api/predict", json=self.payload).status_code, 503)

if __name__ == "__main__":
    unittest.main()
