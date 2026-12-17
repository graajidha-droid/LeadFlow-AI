"""Exercise report generation in a temporary folder. Never publish these outputs."""

import json

from backend.qualification import Offline
from evaluation import evaluate


class Fixture(Offline):
    model = "test-only"
    tokens = (0, 0)
    calls = 0
    complete = False

    def __init__(self, version):
        self.version = version


def test_reports(tmp_path, monkeypatch):
    monkeypatch.delenv("EVAL_INTERVAL_SECONDS", raising=False)
    monkeypatch.setattr(evaluate, "OUT", tmp_path)
    monkeypatch.setattr(evaluate, "Gemini", Fixture)
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    evaluate.main()
    runs = json.loads((tmp_path / "results.json").read_text())["runs"]
    assert len(runs) == 2
    for run in runs:
        assert len(run["cases"]) == 40
        assert sum(map(sum, run["matrix"])) == 23
        assert (tmp_path / (run["version"] + ".png")).stat().st_size > 1000
        assert run["metrics"]["usd_per_case"] is None
    assert (tmp_path / "report.md").exists()
    assert (tmp_path / "comparison.csv").exists()
    for run in runs:
        for row in run["cases"]:
            if row["expected"]["classification"] == "Hot":
                row.update(action="Review · Low confidence", failure=False)
    evaluate.write_reports({"model": "fixture", "runs": runs, "status": "Complete"})
    assert runs[0]["metrics"]["hot_capture"] == 1
    assert runs[0]["metrics"]["hot_booking_offer"] == 0
