import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from pathlib import Path  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

ART = Path(__file__).resolve().parents[1] / "data" / "artifacts"
pytestmark = pytest.mark.skipif(not (ART / "gap_scores.parquet").exists(), reason="run the pipeline first")


def test_api_endpoints():
    from api.main import app

    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    top = c.get("/ranking", params={"top": 5}).json()
    assert [t["rank"] for t in top] == [1, 2, 3, 4, 5]
    d = c.get(f"/districts/{top[0]['district_id']}").json()
    assert d["score"]["rank"] == 1 and len(d["forecast"]) == 4 and d["brief"]
    assert c.get("/districts/99999").status_code == 404
    assert sum(a["chargers"] for a in c.get("/budget").json()) == 100
