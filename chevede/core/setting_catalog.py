"""Default modificabili dei parametri operativi indicati nel documento tecnico."""

from dataclasses import dataclass, field
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from chevede.core.models import SystemSetting


@dataclass(frozen=True)
class SettingDefinition:
    key: str
    value_type: str
    default: Any
    effect: str
    affects_results: bool = False
    validation: dict[str, Any] = field(default_factory=dict)


CATALOG: tuple[SettingDefinition, ...] = (
    SettingDefinition(
        "analysis_sources",
        "string",
        "full",
        "next_batch",
        True,
        {"choices": ["full", "speech"]},
    ),
    SettingDefinition(
        "batch_dispatch_cron",
        "string",
        "*/2 * * * *",
        "worker_restart",
        validation={"min_length": 5},
    ),
    SettingDefinition(
        "batch_dispatch_limit", "integer", 100, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "worker_heartbeat_interval_seconds",
        "integer",
        10,
        "worker_restart",
        validation={"minimum": 1},
    ),
    SettingDefinition(
        "worker_stalled_timeout_seconds",
        "integer",
        120,
        "worker_restart",
        validation={"minimum": 2},
    ),
    SettingDefinition(
        "stalled_recovery_cron",
        "string",
        "*/2 * * * *",
        "worker_restart",
        validation={"min_length": 5},
    ),
    SettingDefinition(
        "stalled_recovery_batch_size", "integer", 100, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "docker_proxy_base_url",
        "string",
        "http://docker-proxy:2375",
        "immediate",
        validation={"min_length": 1},
    ),
    SettingDefinition("docker_proxy_allowed_container_ids", "list", [], "immediate"),
    SettingDefinition(
        "docker_proxy_request_timeout_seconds",
        "integer",
        60,
        "immediate",
        validation={"minimum": 1},
    ),
    SettingDefinition(
        "docker_proxy_stop_timeout_seconds", "integer", 10, "immediate", validation={"minimum": 0}
    ),
    SettingDefinition("vllm_gpu_bindings", "object", {}, "next_batch"),
    SettingDefinition(
        "vllm_startup_poll_seconds", "float", 1.0, "next_batch", validation={"minimum": 0.01}
    ),
    SettingDefinition(
        "gpu_memory_reserve_mib", "integer", 512, "next_batch", validation={"minimum": 0}
    ),
    SettingDefinition(
        "worker_cpu_parallel_jobs", "integer", 2, "worker_restart", validation={"minimum": 1}
    ),
    SettingDefinition(
        "worker_gpu_parallel_jobs", "integer", 1, "worker_restart", validation={"minimum": 1}
    ),
    SettingDefinition(
        "batch_video_hours", "float", 8.0, "next_batch", validation={"minimum": 0.01}
    ),
    SettingDefinition("retry_max_attempts", "integer", 3, "immediate", validation={"minimum": 1}),
    SettingDefinition(
        "retry_backoff_initial_seconds", "integer", 30, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "retry_backoff_max_seconds", "integer", 600, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "vllm_request_timeout_seconds", "integer", 120, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "vllm_api_base_url",
        "string",
        "http://vllm:8000/v1",
        "immediate",
        validation={"min_length": 1},
    ),
    SettingDefinition(
        "vllm_generation_temperature",
        "float",
        0.0,
        "next_batch",
        True,
        {"minimum": 0.0, "maximum": 2.0},
    ),
    SettingDefinition(
        "vllm_generation_max_tokens", "integer", 1024, "next_batch", True, {"minimum": 1}
    ),
    SettingDefinition(
        "vllm_visual_array_max_items", "integer", 8, "next_batch", True, {"minimum": 1}
    ),
    SettingDefinition(
        "vllm_startup_timeout_seconds", "integer", 600, "next_batch", validation={"minimum": 1}
    ),
    SettingDefinition(
        "hf_download_timeout_seconds", "integer", 60, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "hf_download_max_workers", "integer", 4, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "scene_adaptive_threshold", "float", 3.0, "next_batch", True, {"minimum": 0.0}
    ),
    SettingDefinition("scene_apply_display_rotation", "boolean", True, "next_batch", True),
    SettingDefinition(
        "scene_min_duration_seconds", "float", 2.0, "next_batch", True, {"minimum": 0.01}
    ),
    SettingDefinition(
        "scene_max_duration_seconds", "float", 60.0, "next_batch", True, {"minimum": 0.01}
    ),
    SettingDefinition(
        "scene_merge_threshold", "float", 0.9, "next_batch", True, {"minimum": 0.0, "maximum": 1.0}
    ),
    SettingDefinition(
        "scene_sampling_interval_seconds", "float", 10.0, "next_batch", True, {"minimum": 0.01}
    ),
    SettingDefinition(
        "scene_split_similarity_threshold",
        "float",
        0.8,
        "next_batch",
        True,
        {"minimum": 0.0, "maximum": 1.0},
    ),
    SettingDefinition(
        "scene_similarity_width_px", "integer", 128, "next_batch", True, {"minimum": 16}
    ),
    SettingDefinition("scene_frame_width_px", "integer", 768, "next_batch", True, {"minimum": 16}),
    SettingDefinition(
        "scene_jpeg_quality",
        "integer",
        85,
        "next_batch",
        True,
        {"minimum": 1, "maximum": 100},
    ),
    SettingDefinition(
        "preprocess_ffmpeg_timeout_seconds", "integer", 3600, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition("asr_language", "string", "auto", "next_batch", True, {"min_length": 2}),
    SettingDefinition("asr_cpu_threads", "integer", 4, "worker_restart", validation={"minimum": 1}),
    SettingDefinition(
        "asr_runtime_workers", "integer", 1, "worker_restart", validation={"minimum": 1}
    ),
    SettingDefinition(
        "embedding_batch_size", "integer", 32, "next_batch", validation={"minimum": 1}
    ),
    SettingDefinition(
        "web_embedding_cache_models", "integer", 1, "worker_restart", validation={"minimum": 1}
    ),
    SettingDefinition(
        "chat_question_max_chars", "integer", 4096, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "transcript_chunk_target_seconds", "float", 30.0, "next_batch", True, {"minimum": 0.01}
    ),
    SettingDefinition(
        "transcript_chunk_max_seconds", "float", 60.0, "next_batch", True, {"minimum": 0.01}
    ),
    SettingDefinition("asr_vad_enabled", "boolean", True, "next_batch", True, {"choices": [True]}),
    SettingDefinition(
        "chat_results_per_response", "integer", 10, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "search_candidates_per_constraint", "integer", 100, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition("search_rrf_k", "integer", 60, "immediate", validation={"minimum": 1}),
    SettingDefinition(
        "search_max_cosine_distance",
        "float",
        0.8,
        "immediate",
        validation={"minimum": 0.0, "maximum": 2.0},
    ),
    SettingDefinition(
        "search_hnsw_ef_search", "integer", 100, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "search_hnsw_max_scan_tuples", "integer", 20000, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "search_uncertain_score", "float", 0.02, "immediate", validation={"minimum": 0.0}
    ),
    SettingDefinition("chat_max_constraints", "integer", 8, "immediate", validation={"minimum": 2}),
    SettingDefinition("chat_max_results", "integer", 100, "immediate", validation={"minimum": 1}),
    SettingDefinition(
        "chat_widening_attempts", "integer", 2, "immediate", validation={"minimum": 0}
    ),
    SettingDefinition(
        "inventory_scan_interval_minutes", "integer", 60, "immediate", validation={"minimum": 1}
    ),
    SettingDefinition(
        "inventory_fingerprint_bytes",
        "integer",
        1048576,
        "immediate",
        True,
        {"minimum": 1},
    ),
    SettingDefinition(
        "inventory_ffprobe_timeout_seconds",
        "integer",
        120,
        "immediate",
        validation={"minimum": 1},
    ),
    SettingDefinition(
        "inventory_extensions",
        "list",
        ["mp4", "mov", "avi", "mkv", "mxf"],
        "immediate",
        True,
        {"min_length": 1},
    ),
    SettingDefinition("cleanup_temporary_files", "boolean", False, "next_batch"),
    SettingDefinition("cleanup_cron", "string", "*/10 * * * *", "worker_restart"),
    SettingDefinition("cleanup_batch_limit", "integer", 100, "immediate", False, {"minimum": 1}),
    SettingDefinition("pause_audio_for_active_users", "boolean", True, "immediate"),
)


@transaction.atomic
def seed_system_settings() -> int:
    created_count = 0
    for definition in CATALOG:
        defaults = {
            "value_type": definition.value_type,
            "default_value": definition.default,
            "value": definition.default,
            "validation": definition.validation,
            "effect": definition.effect,
            "affects_results": definition.affects_results,
        }
        setting, created = SystemSetting.objects.get_or_create(
            key=definition.key, defaults=defaults
        )
        if created:
            created_count += 1
        elif any(
            getattr(setting, field) != value
            for field, value in defaults.items()
            if field != "value"
        ):
            raise ValidationError(f"La definizione di {definition.key} diverge dal catalogo")
    return created_count
