from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.urls import URLPattern, path, reverse
from django.utils import timezone
from pydantic import ValidationError as PydanticValidationError

from chevede.core.batch_commands import LABELS, BatchCommand, control_batch
from chevede.core.hf_import import HuggingFaceModelImport
from chevede.core.model_import import LocalModelImport
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    Archive,
    ArchiveScan,
    BatchVideo,
    ConfigurationSnapshot,
    CoresidentValidation,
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
from chevede.core.run_service import publish_analysis_run
from chevede.jobs.tasks import enqueue_huggingface_model_import, enqueue_local_model_import


class LocalModelImportForm(forms.Form):
    metadata = forms.JSONField(
        label="Metadati del modello (JSON)", widget=forms.Textarea(attrs={"rows": 12})
    )

    def clean_metadata(self) -> dict[str, object]:
        try:
            request = LocalModelImport.model_validate(self.cleaned_data["metadata"])
        except PydanticValidationError as error:
            raise forms.ValidationError(str(error)) from error
        return request.model_dump(mode="json")


class HuggingFaceModelImportForm(forms.Form):
    metadata = forms.JSONField(
        label="Metadati Hugging Face (JSON)", widget=forms.Textarea(attrs={"rows": 15})
    )

    def clean_metadata(self) -> dict[str, object]:
        try:
            request = HuggingFaceModelImport.model_validate(self.cleaned_data["metadata"])
        except PydanticValidationError as error:
            raise forms.ValidationError(str(error)) from error
        return request.model_dump(mode="json")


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
    change_list_template = "admin/core/modelrecord/change_list.html"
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

    def get_urls(self) -> list[URLPattern]:
        own_urls = [
            path(
                "import-local/",
                self.admin_site.admin_view(self.import_local_view),
                name="core_modelrecord_import_local",
            ),
            path(
                "import-huggingface/",
                self.admin_site.admin_view(self.import_huggingface_view),
                name="core_modelrecord_import_huggingface",
            ),
        ]
        return own_urls + super().get_urls()

    def import_local_view(self, request: HttpRequest) -> HttpResponse:
        if not request.user.is_superuser:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        form = LocalModelImportForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            job_id = enqueue_local_model_import(form.cleaned_data["metadata"])
            self.message_user(request, f"Importazione accodata: job {job_id}")
            return redirect(reverse("admin:core_modelrecord_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": "Importa un modello locale",
            "opts": self.model._meta,
            "form": form,
        }
        return render(request, "admin/core/modelrecord/import_local.html", context)

    def import_huggingface_view(self, request: HttpRequest) -> HttpResponse:
        if not request.user.is_superuser:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        form = HuggingFaceModelImportForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            job_id = enqueue_huggingface_model_import(form.cleaned_data["metadata"])
            self.message_user(request, f"Importazione Hugging Face accodata: job {job_id}")
            return redirect(reverse("admin:core_modelrecord_changelist"))
        context = {
            **self.admin_site.each_context(request),
            "title": "Importa un modello da Hugging Face",
            "opts": self.model._meta,
            "form": form,
        }
        return render(request, "admin/core/modelrecord/import_huggingface.html", context)


@admin.register(ModelProfileValidation)
class ModelProfileValidationAdmin(admin.ModelAdmin):
    list_display = ("model", "profile", "measured_vram_mib", "benchmark_passed", "enabled")
    list_filter = ("profile", "benchmark_passed", "enabled")
    readonly_fields = (
        "license_reviewed_by",
        "license_reviewed_at",
        "enabled",
        "activated_by",
        "activated_at",
    )
    actions = ("approve_license", "activate_model")

    def get_readonly_fields(
        self, request: HttpRequest, obj: ModelProfileValidation | None = None
    ) -> tuple[str, ...]:
        base = tuple(self.readonly_fields)
        return base + (("model", "profile") if obj is not None else ())

    def has_add_permission(self, request: HttpRequest) -> bool:
        return request.user.is_superuser

    def has_change_permission(
        self, request: HttpRequest, obj: ModelProfileValidation | None = None
    ) -> bool:
        return request.user.is_superuser

    def has_delete_permission(
        self, request: HttpRequest, obj: ModelProfileValidation | None = None
    ) -> bool:
        return False

    @admin.action(description="Conferma la verifica della licenza")
    def approve_license(
        self, request: HttpRequest, queryset: QuerySet[ModelProfileValidation]
    ) -> None:
        if not request.user.is_superuser:
            raise ValidationError("Solo l'amministratore può verificare una licenza")
        for validation in queryset:
            validation.license_reviewed_by = request.user
            validation.license_reviewed_at = timezone.now()
            validation.save()
        self.message_user(request, "Licenze verificate per i modelli selezionati")

    @admin.action(description="Attiva sul profilo dopo licenza e benchmark")
    def activate_model(
        self, request: HttpRequest, queryset: QuerySet[ModelProfileValidation]
    ) -> None:
        if not request.user.is_superuser:
            raise ValidationError("Solo l'amministratore può attivare un modello")
        activated = 0
        for validation in queryset:
            validation.enabled = True
            validation.activated_by = request.user
            validation.activated_at = timezone.now()
            try:
                validation.save()
            except ValidationError as error:
                self.message_user(request, f"{validation}: {error}", level=messages.ERROR)
                continue
            activated += 1
        self.message_user(request, f"Modelli attivati: {activated}")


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
    readonly_fields = ("status", "trial", "published", "published_at", "created_by", "created_at")
    actions = ("publish_selected",)

    def has_add_permission(self, request: HttpRequest) -> bool:
        return request.user.is_superuser

    def has_change_permission(self, request: HttpRequest, obj: AnalysisRun | None = None) -> bool:
        return request.user.is_superuser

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

    @admin.action(description="Pubblica la run selezionata")
    def publish_selected(self, request: HttpRequest, queryset: QuerySet[AnalysisRun]) -> None:
        if not request.user.is_superuser:
            raise ValidationError("Solo l'amministratore può pubblicare una run")
        if queryset.count() != 1:
            self.message_user(request, "Seleziona una sola run", level=messages.ERROR)
            return
        run = queryset.get()
        try:
            publish_analysis_run(run.pk)
        except ValidationError as error:
            self.message_user(request, str(error), level=messages.ERROR)
            return
        self.message_user(request, f"Run pubblicata: {run}")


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
    list_display = (
        "id",
        "run",
        "status",
        "gpu_index",
        "pause_requested",
        "stop_requested",
        "controller_error_code",
        "created_at",
    )
    list_filter = ("status", "run")
    readonly_fields = ("run", "status", "gpu_index", "duration_ms", "config_hash", "created_at")
    actions = ("pause_selected", "stop_selected", "resume_selected", "retry_selected")

    def has_operate_permission(self, request: HttpRequest) -> bool:
        return request.user.is_active and request.user.is_superuser

    def _operate(
        self, request: HttpRequest, queryset: QuerySet[AnalysisBatch], command: BatchCommand
    ) -> None:
        for batch_id in queryset.order_by("pk").values_list("pk", flat=True):
            try:
                job_id = control_batch(batch_id, command, actor=request.user)
            except ValidationError as error:
                self.message_user(request, f"Lotto {batch_id}: {error}", level=messages.ERROR)
                continue
            suffix = f" — job {job_id}" if job_id is not None else ""
            if job_id is None and command in {"resume", "retry"}:
                suffix = " — in attesa dell'assegnazione GPU"
            self.message_user(request, f"Lotto {batch_id}: {LABELS[command]}{suffix}")

    @admin.action(description="Sospendi i lotti selezionati", permissions=["operate"])
    def pause_selected(self, request: HttpRequest, queryset: QuerySet[AnalysisBatch]) -> None:
        self._operate(request, queryset, "pause")

    @admin.action(description="Ferma i lotti selezionati", permissions=["operate"])
    def stop_selected(self, request: HttpRequest, queryset: QuerySet[AnalysisBatch]) -> None:
        self._operate(request, queryset, "stop")

    @admin.action(description="Riprendi i lotti sospesi o fermati", permissions=["operate"])
    def resume_selected(self, request: HttpRequest, queryset: QuerySet[AnalysisBatch]) -> None:
        self._operate(request, queryset, "resume")

    @admin.action(
        description="Rilancia le unità in errore dei lotti selezionati", permissions=["operate"]
    )
    def retry_selected(self, request: HttpRequest, queryset: QuerySet[AnalysisBatch]) -> None:
        self._operate(request, queryset, "retry")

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


@admin.register(CoresidentValidation)
class CoresidentValidationAdmin(admin.ModelAdmin):
    list_display = (
        "snapshot",
        "gpu_index",
        "measured_peak_vram_mib",
        "benchmark_passed",
        "benchmarked_at",
        "verified_by",
    )
    list_filter = ("benchmark_passed", "gpu_index")

    def has_add_permission(self, request: HttpRequest) -> bool:
        return request.user.is_superuser

    def has_change_permission(
        self, request: HttpRequest, obj: CoresidentValidation | None = None
    ) -> bool:
        return request.user.is_superuser
