from django.contrib import admin
from django.http import HttpRequest

from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    Archive,
    ArchiveScan,
    BatchVideo,
    ConfigurationSnapshot,
    Correction,
    HardwareGpu,
    HardwareProfile,
    ModelProfileValidation,
    ModelRecord,
    PipelineStep,
    PromptVersion,
    RunVideo,
    Scene,
    SnapshotModel,
    SystemSetting,
    SystemSettingRevision,
    Video,
)


class HardwareGpuInline(admin.TabularInline):
    model = HardwareGpu
    extra = 0


@admin.register(HardwareProfile)
class HardwareProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "strategy", "active", "updated_at")
    list_filter = ("strategy", "active")
    search_fields = ("name",)
    inlines = (HardwareGpuInline,)


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value_type", "effect", "affects_results", "version", "updated_at")
    list_filter = ("value_type", "effect", "affects_results")
    search_fields = ("key",)
    readonly_fields = ("version", "updated_by", "updated_at")

    def get_readonly_fields(
        self, request: HttpRequest, obj: SystemSetting | None = None
    ) -> tuple[str, ...]:
        base = ("version", "updated_by", "updated_at")
        if obj is None:
            return base
        return base + (
            "key",
            "value_type",
            "default_value",
            "validation",
            "effect",
            "affects_results",
        )

    def save_model(
        self, request: HttpRequest, obj: SystemSetting, form: object, change: bool
    ) -> None:
        obj.updated_by = request.user
        obj.save()


@admin.register(SystemSettingRevision)
class SystemSettingRevisionAdmin(admin.ModelAdmin):
    list_display = ("setting", "version", "changed_by", "changed_at")
    readonly_fields = ("setting", "version", "value", "changed_by", "changed_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: SystemSettingRevision | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: SystemSettingRevision | None = None
    ) -> bool:
        return False


@admin.register(ModelRecord)
class ModelRecordAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "runtime", "revision", "license_name", "created_at")
    list_filter = ("type", "runtime")
    search_fields = ("name", "revision", "checksum", "license_name")
    readonly_fields = (
        "name",
        "type",
        "runtime",
        "local_path",
        "revision",
        "checksum",
        "quantization",
        "runtime_parameters",
        "supported_languages",
        "license_name",
        "created_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: ModelRecord | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: ModelRecord | None = None) -> bool:
        return False


@admin.register(ModelProfileValidation)
class ModelProfileValidationAdmin(admin.ModelAdmin):
    list_display = ("model", "profile", "measured_vram_mib", "benchmark_passed", "enabled")
    list_filter = ("profile", "benchmark_passed", "enabled")
    readonly_fields = (
        "model",
        "profile",
        "measured_vram_mib",
        "benchmark_passed",
        "benchmarked_at",
        "license_reviewed_by",
        "license_reviewed_at",
        "enabled",
        "activated_by",
        "activated_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: ModelProfileValidation | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: ModelProfileValidation | None = None
    ) -> bool:
        return False


@admin.register(PromptVersion)
class PromptVersionAdmin(admin.ModelAdmin):
    list_display = ("name", "version", "checksum", "created_by", "created_at")
    search_fields = ("name", "template")
    readonly_fields = ("checksum", "created_by", "created_at")

    def save_model(
        self, request: HttpRequest, obj: PromptVersion, form: object, change: bool
    ) -> None:
        obj.created_by = request.user
        obj.save()

    def has_change_permission(self, request: HttpRequest, obj: PromptVersion | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: PromptVersion | None = None) -> bool:
        return False


@admin.register(ConfigurationSnapshot)
class ConfigurationSnapshotAdmin(admin.ModelAdmin):
    list_display = ("digest", "created_at")
    readonly_fields = ("digest", "payload", "created_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: ConfigurationSnapshot | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: ConfigurationSnapshot | None = None
    ) -> bool:
        return False


@admin.register(SnapshotModel)
class SnapshotModelAdmin(admin.ModelAdmin):
    list_display = ("snapshot", "role", "model")
    readonly_fields = ("snapshot", "role", "model")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: SnapshotModel | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: SnapshotModel | None = None) -> bool:
        return False


@admin.register(Archive)
class ArchiveAdmin(admin.ModelAdmin):
    list_display = ("name", "mount_path", "enabled")
    search_fields = ("name", "mount_path")
    filter_horizontal = ("allowed_groups",)


@admin.register(ArchiveScan)
class ArchiveScanAdmin(admin.ModelAdmin):
    list_display = ("archive", "status", "files_seen", "probe_errors", "started_at")
    list_filter = ("status", "archive")
    readonly_fields = (
        "archive",
        "status",
        "settings_snapshot",
        "config_hash",
        "files_seen",
        "probe_errors",
        "error_code",
        "started_at",
        "finished_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: ArchiveScan | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: ArchiveScan | None = None) -> bool:
        return False


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ("title", "filename", "archive", "present", "probe_error", "updated_at")
    list_filter = ("archive", "present", "probe_error")
    search_fields = ("title", "filename", "relative_path")
    readonly_fields = (
        "archive",
        "relative_path",
        "filename",
        "technical_metadata",
        "size_bytes",
        "modified_ns",
        "edge_checksum",
        "present",
        "probe_error",
        "duplicate_of",
        "last_seen_scan",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False


@admin.register(AnalysisRun)
class AnalysisRunAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "published", "created_at")
    list_filter = ("status", "published")
    readonly_fields = ("status", "published", "published_at", "created_by", "created_at")

    def get_readonly_fields(
        self, request: HttpRequest, obj: AnalysisRun | None = None
    ) -> tuple[str, ...]:
        base = tuple(self.readonly_fields)
        return base + (("configuration",) if obj is not None else ())

    def save_model(
        self, request: HttpRequest, obj: AnalysisRun, form: object, change: bool
    ) -> None:
        if not change:
            obj.created_by = request.user
        obj.save()

    def has_delete_permission(self, request: HttpRequest, obj: AnalysisRun | None = None) -> bool:
        return False


@admin.register(RunVideo)
class RunVideoAdmin(admin.ModelAdmin):
    list_display = ("run", "video", "created_at")
    list_filter = ("run",)

    def has_change_permission(self, request: HttpRequest, obj: RunVideo | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: RunVideo | None = None) -> bool:
        return False


@admin.register(AnalysisBatch)
class AnalysisBatchAdmin(admin.ModelAdmin):
    list_display = ("id", "run", "status", "gpu_index", "created_at")
    list_filter = ("status", "run")
    readonly_fields = ("run", "status", "gpu_index", "duration_ms", "config_hash", "created_at")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: AnalysisBatch | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: AnalysisBatch | None = None) -> bool:
        return False


@admin.register(BatchVideo)
class BatchVideoAdmin(admin.ModelAdmin):
    list_display = ("batch", "video", "position")
    list_filter = ("batch",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: BatchVideo | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: BatchVideo | None = None) -> bool:
        return False


@admin.register(PipelineStep)
class PipelineStepAdmin(admin.ModelAdmin):
    list_display = ("run", "video", "name", "unit_key", "status", "attempts", "updated_at")
    list_filter = ("name", "status", "run")
    search_fields = ("video__title", "unit_key", "error_code")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: PipelineStep | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: PipelineStep | None = None) -> bool:
        return False


@admin.register(Scene)
class SceneAdmin(admin.ModelAdmin):
    list_display = ("run", "video", "position", "start_ms", "end_ms")
    list_filter = ("run",)
    readonly_fields = (
        "run",
        "video",
        "position",
        "start_ms",
        "end_ms",
        "representative_frame",
        "config_hash",
    )

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Scene | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Scene | None = None) -> bool:
        return False


@admin.register(Correction)
class CorrectionAdmin(admin.ModelAdmin):
    list_display = ("run", "video", "target_type", "field_name", "author", "created_at")
    list_filter = ("target_type", "run")
    search_fields = ("video__title", "field_name")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Correction | None = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Correction | None = None) -> bool:
        return False
