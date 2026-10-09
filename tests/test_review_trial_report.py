import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.review_trial_report import review_rows


def _report() -> dict[str, object]:
    return {
        "run_id": 8,
        "videos": [
            {
                "id": 2,
                "title": "Clip",
                "filename": "clip.mp4",
                "path": "/archive/clip.mp4",
                "segments": 1,
                "scenes": 2,
                "descriptions": 1,
            }
        ],
        "evidence": {
            "transcript_segments": [
                {
                    "id": 3,
                    "video_id": 2,
                    "start_ms": 120000,
                    "end_ms": 124000,
                    "speaker": "Voce 1",
                    "text": '=HYPERLINK("bad")',
                }
            ],
            "scenes": [
                {
                    "id": 4,
                    "video_id": 2,
                    "start_ms": 60000,
                    "end_ms": 90000,
                    "representative_frame": "/work/frame.jpg",
                    "description": "Un cane corre",
                    "structured_description": {"objects": ["cane"]},
                },
                {
                    "id": 5,
                    "video_id": 2,
                    "start_ms": 90000,
                    "end_ms": 120000,
                    "representative_frame": "/work/frame2.jpg",
                    "description": "",
                    "structured_description": None,
                },
            ],
        },
    }


def test_review_rows_expose_missing_descriptions_and_inert_content() -> None:
    rows = review_rows(_report())
    counts = {row["kind"]: row for row in rows[:3]}
    assert counts["transcript_count"]["actual_count"] == "1"
    assert counts["scene_count"]["actual_count"] == "2"
    assert counts["description_count"]["actual_count"] == "1"
    assert rows[3]["minute"] == "2.0"
    assert rows[3]["content"] == '\'=HYPERLINK("bad")'
    assert rows[5]["content"] == ""
    assert rows[4]["structured_description"] == '{"objects": ["cane"]}'
    assert rows[5]["review_result"] == ""


def test_review_rows_requires_evidence() -> None:
    report = _report()
    del report["evidence"]
    with pytest.raises(TypeError, match="--include-evidence"):
        review_rows(report)


def test_review_cli_creates_csv(tmp_path: Path) -> None:
    source = tmp_path / "report.json"
    destination = tmp_path / "review.csv"
    source.write_text(json.dumps(_report()), encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "tools/review_trial_report.py"
    subprocess.run([sys.executable, str(script), str(source), str(destination)], check=True)
    with destination.open(encoding="utf-8", newline="") as source_file:
        rows = list(csv.DictReader(source_file))
    assert len(rows) == 6
    assert rows[-1]["frame"] == "/work/frame2.jpg"
