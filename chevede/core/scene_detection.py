"""Rilevamento e normalizzazione delle scene su CPU tramite PyAV."""

import os
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import av
import cv2
import numpy as np
from pydantic import BaseModel, Field, model_validator
from pydantic import ValidationError as PydanticValidationError
from scenedetect import SceneManager, open_video
from scenedetect.detectors import AdaptiveDetector
from scenedetect.video_stream import VideoOpenFailure


class SceneFailure(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SceneSettings(BaseModel):
    apply_display_rotation: bool = False
    adaptive_threshold: float = Field(ge=0)
    min_duration_seconds: float = Field(gt=0)
    max_duration_seconds: float = Field(gt=0)
    merge_threshold: float = Field(ge=0, le=1)
    sampling_interval_seconds: float = Field(gt=0)
    split_similarity_threshold: float = Field(ge=0, le=1)
    similarity_width_px: int = Field(ge=16)
    frame_width_px: int = Field(ge=16)
    jpeg_quality: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def valid_durations(self) -> "SceneSettings":
        if self.min_duration_seconds > self.max_duration_seconds:
            raise ValueError("La durata minima di scena supera quella massima")
        return self


@dataclass(frozen=True)
class SceneSpan:
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class DetectedScene:
    position: int
    start_ms: int
    end_ms: int
    frame_path: Path


def load_scene_settings(payload: dict[str, Any]) -> SceneSettings:
    names = {
        "scene_adaptive_threshold": "adaptive_threshold",
        "scene_min_duration_seconds": "min_duration_seconds",
        "scene_max_duration_seconds": "max_duration_seconds",
        "scene_merge_threshold": "merge_threshold",
        "scene_sampling_interval_seconds": "sampling_interval_seconds",
        "scene_split_similarity_threshold": "split_similarity_threshold",
        "scene_similarity_width_px": "similarity_width_px",
        "scene_frame_width_px": "frame_width_px",
        "scene_jpeg_quality": "jpeg_quality",
    }
    saved = payload.get("settings", {})
    missing = names.keys() - saved.keys()
    if missing:
        raise SceneFailure("missing_scene_settings")
    try:
        return SceneSettings.model_validate(
            {
                **{alias: saved[key]["value"] for key, alias in names.items()},
                "apply_display_rotation": saved.get(
                    "scene_apply_display_rotation", {"value": False}
                )["value"],
            }
        )
    except (KeyError, TypeError, PydanticValidationError) as error:
        raise SceneFailure("invalid_scene_settings") from error


def histogram_similarity(left: np.ndarray, right: np.ndarray) -> float:
    def histogram(frame: np.ndarray) -> np.ndarray:
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        values = cv2.calcHist([hsv], [0, 1], None, [32, 32], [0, 180, 0, 256])
        return cv2.normalize(values, values, alpha=1.0, norm_type=cv2.NORM_L1)

    distance = cv2.compareHist(histogram(left), histogram(right), cv2.HISTCMP_BHATTACHARYYA)
    return float(max(0.0, min(1.0, 1.0 - distance)))


def refine_scene_spans(
    spans: list[SceneSpan],
    settings: SceneSettings,
    similarity: Callable[[int, int], float],
) -> list[SceneSpan]:
    if not spans:
        return []
    merged: list[SceneSpan] = [spans[0]]
    for current in spans[1:]:
        previous = merged[-1]
        left = (previous.start_ms + previous.end_ms) // 2
        right = (current.start_ms + current.end_ms) // 2
        if similarity(left, right) >= settings.merge_threshold:
            merged[-1] = SceneSpan(previous.start_ms, current.end_ms)
        else:
            merged.append(current)

    maximum = round(settings.max_duration_seconds * 1000)
    minimum = round(settings.min_duration_seconds * 1000)
    interval = max(1, round(settings.sampling_interval_seconds * 1000))
    result: list[SceneSpan] = []
    for span in merged:
        start = span.start_ms
        while span.end_ms - start > maximum:
            limit = min(start + maximum, span.end_ms - minimum)
            candidates = range(start + max(minimum, interval), limit + 1, interval)
            scores = [
                (
                    similarity(
                        max(start, point - interval // 2),
                        min(span.end_ms - 1, point + interval // 2),
                    ),
                    point,
                )
                for point in candidates
            ]
            changed = [item for item in scores if item[0] <= settings.split_similarity_threshold]
            split = min(changed)[1] if changed else limit
            if split <= start:
                raise SceneFailure("invalid_scene_settings")
            result.append(SceneSpan(start, split))
            start = split
        result.append(SceneSpan(start, span.end_ms))
    return result


def detect_scenes(
    source: Path, destination_dir: Path, settings: SceneSettings
) -> list[DetectedScene]:
    try:
        rotation = 0
        if settings.apply_display_rotation:
            with av.open(str(source)) as container:
                first_frame = next(container.decode(video=0), None)
                if first_frame is None:
                    raise SceneFailure("invalid_video")
                rotation = first_frame.rotation
            if rotation % 90:
                raise SceneFailure("unsupported_display_rotation")
        video = open_video(source, backend="pyav")
        if video.BACKEND_NAME != "pyav":
            raise SceneFailure("pyav_unavailable")
        manager = SceneManager()
        manager.add_detector(
            AdaptiveDetector(
                adaptive_threshold=settings.adaptive_threshold,
                min_scene_len=settings.min_duration_seconds,
            )
        )
        manager.detect_scenes(video)
        raw = [
            SceneSpan(round(start.seconds * 1000), round(end.seconds * 1000))
            for start, end in manager.get_scene_list(start_in_scene=True)
        ]
        if not raw:
            duration_ms = round(video.duration.seconds * 1000)
            if duration_ms <= 0:
                raise SceneFailure("invalid_video")
            raw = [SceneSpan(0, duration_ms)]
        samples: dict[int, np.ndarray] = {}

        def frame_at(position_ms: int, *, width: int) -> np.ndarray:
            timestamp = max(0, position_ms) / 1000
            video.seek(timestamp)
            frame = video.read()
            if not isinstance(frame, np.ndarray):
                raise SceneFailure("frame_decode_failed")
            if rotation:
                frame = np.rot90(frame, k=rotation // 90)
            height, original_width = frame.shape[:2]
            target_width = min(width, original_width)
            target_height = max(1, round(height * target_width / original_width))
            return cv2.resize(frame, (target_width, target_height), interpolation=cv2.INTER_AREA)

        def similarity(left_ms: int, right_ms: int) -> float:
            for position_ms in (left_ms, right_ms):
                if position_ms not in samples:
                    samples[position_ms] = frame_at(position_ms, width=settings.similarity_width_px)
            return histogram_similarity(samples[left_ms], samples[right_ms])

        spans = refine_scene_spans(raw, settings, similarity)
        destination_dir.mkdir(parents=True, exist_ok=True)
        scenes: list[DetectedScene] = []
        for position, span in enumerate(spans):
            midpoint = (span.start_ms + span.end_ms) // 2
            frame = frame_at(midpoint, width=settings.frame_width_px)
            success, encoded = cv2.imencode(
                ".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, settings.jpeg_quality]
            )
            if not success:
                raise SceneFailure("jpeg_encode_failed")
            destination = destination_dir / f"scene-{position:05d}.jpg"
            temporary = destination_dir / f"scene-{position:05d}-{uuid.uuid4().hex}.jpg"
            try:
                temporary.write_bytes(encoded.tobytes())
                os.replace(temporary, destination)
            finally:
                temporary.unlink(missing_ok=True)
            scenes.append(DetectedScene(position, span.start_ms, span.end_ms, destination))
        return scenes
    except SceneFailure:
        raise
    except OSError as error:
        raise SceneFailure("source_unavailable") from error
    except (ValueError, RuntimeError, VideoOpenFailure) as error:
        raise SceneFailure("invalid_video") from error
