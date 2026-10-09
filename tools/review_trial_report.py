"""Create a human review worksheet from an exported trial report.

Usage: python tools/review_trial_report.py report.json review.csv
"""

import argparse
import csv
import json
from pathlib import Path
from typing import Any

FIELDS = (
    "run_id",
    "video_id",
    "title",
    "filename",
    "path",
    "kind",
    "item_id",
    "minute",
    "start_ms",
    "end_ms",
    "speaker",
    "frame",
    "content",
    "structured_description",
    "expected_count",
    "actual_count",
    "review_result",
    "review_note",
)


def _cell(value: Any) -> str:
    """Keep archive and model text inert when the CSV is opened in a spreadsheet."""
    result = "" if value is None else str(value)
    if result.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + result
    return result


def review_rows(report: dict[str, Any]) -> list[dict[str, str]]:
    evidence = report.get("evidence")
    if not isinstance(evidence, dict):
        raise TypeError("Il rapporto richiede --include-evidence")
    videos = {video["id"]: video for video in report["videos"]}
    rows: list[dict[str, str]] = []

    def add(video_id: int, kind: str, **values: Any) -> None:
        video = videos[video_id]
        raw = {
            "run_id": report["run_id"],
            "video_id": video_id,
            "title": video["title"],
            "filename": video["filename"],
            "path": video["path"],
            "kind": kind,
            **values,
        }
        rows.append({field: _cell(raw.get(field)) for field in FIELDS})

    for video_id, video in videos.items():
        add(video_id, "transcript_count", expected_count=video["segments"], actual_count=0)
        add(video_id, "scene_count", expected_count=video["scenes"], actual_count=0)
        add(video_id, "description_count", expected_count=video["scenes"], actual_count=0)

    counts = {
        (video_id, kind): 0
        for video_id in videos
        for kind in ("transcript_count", "scene_count", "description_count")
    }
    for segment in evidence.get("transcript_segments", []):
        video_id = segment["video_id"]
        counts[video_id, "transcript_count"] += 1
        add(
            video_id,
            "transcript",
            item_id=segment["id"],
            minute=round(segment["start_ms"] / 60000, 2),
            start_ms=segment["start_ms"],
            end_ms=segment["end_ms"],
            speaker=segment["speaker"],
            content=segment["text"],
        )
    for scene in evidence.get("scenes", []):
        video_id = scene["video_id"]
        counts[video_id, "scene_count"] += 1
        if scene["description"]:
            counts[video_id, "description_count"] += 1
        add(
            video_id,
            "scene",
            item_id=scene["id"],
            minute=round(scene["start_ms"] / 60000, 2),
            start_ms=scene["start_ms"],
            end_ms=scene["end_ms"],
            frame=scene["representative_frame"],
            content=scene["description"],
            structured_description=json.dumps(scene["structured_description"], ensure_ascii=False)
            if scene.get("structured_description") is not None
            else "",
        )
    for row in rows:
        if row["kind"].endswith("_count"):
            row["actual_count"] = str(counts[int(row["video_id"]), row["kind"]])
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    rows = review_rows(report)
    with args.output.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
