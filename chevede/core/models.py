"""Configurazione persistente condivisa dai processi CHEVEDE."""

import hashlib
import uuid
from pathlib import PurePosixPath
from typing import ClassVar

from django.conf import settings
from django.contrib.auth.models import Group
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.transaction import atomic
from pgvector.django import HnswIndex, VectorField
from pydantic import ValidationError as PydanticValidationError

from chevede.core.configuration import ConfigurationPayload, configuration_digest
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.model_registry import MODEL_RUNTIMES, validate_runtime_parameters
from chevede.core.setting_schema import validate_setting_value


class HardwareProfile(models.Model):
    class Strategy(models.TextChoices):
        PHASED = "phased", "A fasi"
        CORESIDENT = "coresident", "Co-residente"

    name = models.CharField("nome", max_length=160, unique=True)
    strategy = models.CharField(
        "strategia GPU",
        max_length=16,
        choices=Strategy.choices,
        default=Strategy.PHASED,
        help_text="Effetto: prossimo lotto. 'Co-residente' richiede misure reali prima dell'uso.",
    )
    active = models.BooleanField("attivo", default=False)
    created_at = models.DateTimeField("creato il", auto_now_add=True)
    updated_at = models.DateTimeField("aggiornato il", auto_now=True)

    class Meta:
        verbose_name = "profilo hardware"
        verbose_name_plural = "profili hardware"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["active"],
                condition=Q(active=True),
                name="one_active_hardware_profile",
            )
        ]

    def __str__(self) -> str:
        return self.name


class HardwareGpu(models.Model):
    profile = models.ForeignKey(
        HardwareProfile,
        on_delete=models.CASCADE,
        related_name="gpus",
        verbose_name="profilo",
    )
    device_index = models.PositiveIntegerField(
        "indice GPU", help_text="Indice CUDA; effetto: riavvio worker."
    )
    vram_mib = models.PositiveIntegerField(
        "VRAM configurata (MiB)",
        validators=[MinValueValidator(1)],
        help_text="Capacità dichiarata; verificare sul dispositivo. Effetto: riavvio worker.",
    )
    created_at = models.DateTimeField("creata il", auto_now_add=True)

    class Meta:
        verbose_name = "GPU del profilo"
        verbose_name_plural = "GPU del profilo"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["profile", "device_index"], name="unique_gpu_in_profile"
            ),
            models.CheckConstraint(condition=Q(vram_mib__gt=0), name="positive_gpu_vram"),
        ]
        ordering: ClassVar[list[str]] = ["device_index"]

    def __str__(self) -> str:
        return f"{self.profile}: GPU {self.device_index}"


class SystemSetting(models.Model):
    class ValueType(models.TextChoices):
        BOOLEAN = "boolean", "Booleano"
        INTEGER = "integer", "Intero"
        FLOAT = "float", "Decimale"
        STRING = "string", "Testo"
        LIST = "list", "Lista"
        OBJECT = "object", "Oggetto"

    class Effect(models.TextChoices):
        IMMEDIATE = "immediate", "Subito"
        NEXT_BATCH = "next_batch", "Prossimo lotto"
        WORKER_RESTART = "worker_restart", "Riavvio worker"

    key = models.SlugField("chiave", max_length=120, unique=True)
    value_type = models.CharField("tipo", max_length=12, choices=ValueType.choices)
    default_value = models.JSONField("valore predefinito", blank=True)
    value = models.JSONField("valore attuale", blank=True)
    validation = models.JSONField("regole di validazione", default=dict, blank=True)
    effect = models.CharField("effetto", max_length=16, choices=Effect.choices)
    affects_results = models.BooleanField("influenza i risultati", default=False)
    version = models.PositiveIntegerField("versione", default=1, editable=False)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="setting_updates",
        verbose_name="aggiornato da",
    )
    updated_at = models.DateTimeField("aggiornato il", auto_now=True)

    class Meta:
        verbose_name = "impostazione di sistema"
        verbose_name_plural = "impostazioni di sistema"
        ordering: ClassVar[list[str]] = ["key"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(condition=Q(version__gt=0), name="positive_setting_version")
        ]

    def clean(self) -> None:
        super().clean()
        for field_name in ("default_value", "value"):
            try:
                validate_setting_value(self.value_type, getattr(self, field_name), self.validation)
            except (ValueError, PydanticValidationError) as exc:
                raise ValidationError({field_name: str(exc)}) from exc

    def save(self, *args: object, **kwargs: object) -> None:
        if kwargs.get("update_fields") is not None:
            raise ValueError("Gli aggiornamenti parziali delle impostazioni non sono supportati")
        self.full_clean()
        with atomic():
            if self.pk is not None:
                previous = SystemSetting.objects.select_for_update().get(pk=self.pk)
                immutable_fields = (
                    "key",
                    "value_type",
                    "default_value",
                    "validation",
                    "effect",
                    "affects_results",
                )
                if any(
                    getattr(self, field) != getattr(previous, field) for field in immutable_fields
                ):
                    raise ValidationError("La definizione è immutabile: creare una nuova chiave")
                if self.value == previous.value:
                    return
                self.version = previous.version + 1
            else:
                self.version = 1
            super().save(*args, **kwargs)
            SystemSettingRevision.objects.create(
                setting=self,
                version=self.version,
                value=self.value,
                changed_by=self.updated_by,
            )

    def __str__(self) -> str:
        return self.key


class SystemSettingRevision(models.Model):
    setting = models.ForeignKey(
        SystemSetting,
        on_delete=models.PROTECT,
        related_name="revisions",
        verbose_name="impostazione",
    )
    version = models.PositiveIntegerField("versione")
    value = models.JSONField("valore")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="setting_revisions",
        verbose_name="modificata da",
    )
    changed_at = models.DateTimeField("modificata il", auto_now_add=True)

    class Meta:
        verbose_name = "revisione impostazione"
        verbose_name_plural = "revisioni impostazioni"
        ordering: ClassVar[list[str]] = ["-changed_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["setting", "version"], name="unique_setting_revision")
        ]

    def __str__(self) -> str:
        return f"{self.setting.key} v{self.version}"


class ModelRecord(models.Model):
    class Type(models.TextChoices):
        ASR = "asr", "Trascrizione"
        DIARIZATION = "diarization", "Diarizzazione"
        VLM = "vlm", "Descrizione visiva"
        LLM = "llm", "Chat"
        EMBEDDING = "embedding", "Embedding"

    class Runtime(models.TextChoices):
        FASTER_WHISPER = "faster_whisper", "faster-whisper"
        PYANNOTE = "pyannote", "pyannote.audio"
        VLLM = "vllm", "vLLM"
        SENTENCE_TRANSFORMERS = "sentence_transformers", "sentence-transformers"

    name = models.CharField("nome", max_length=200)
    type = models.CharField("tipo", max_length=16, choices=Type.choices)
    runtime = models.CharField("runtime", max_length=32, choices=Runtime.choices)
    local_path = models.CharField(
        "percorso locale",
        max_length=1024,
        help_text="Directory nel container sotto /models; effetto: prossima run.",
    )
    revision = models.CharField("revisione origine", max_length=200)
    checksum = models.CharField("SHA-256", max_length=64)
    quantization = models.CharField("quantizzazione", max_length=80, blank=True)
    runtime_parameters = models.JSONField("parametri runtime", default=dict, blank=True)
    supported_languages = models.JSONField("lingue supportate", default=list, blank=True)
    license_name = models.CharField("licenza dichiarata", max_length=200)
    created_at = models.DateTimeField("registrato il", auto_now_add=True)

    class Meta:
        verbose_name = "modello"
        verbose_name_plural = "modelli"

    def clean(self) -> None:
        super().clean()
        path = PurePosixPath(self.local_path)
        if (
            not self.local_path.startswith("/models/")
            or ".." in path.parts
            or path == PurePosixPath("/models")
        ):
            raise ValidationError({"local_path": "Il percorso deve essere sotto /models"})
        if self.runtime not in MODEL_RUNTIMES.get(self.type, frozenset()):
            raise ValidationError({"runtime": "Runtime non supportato per questo tipo"})
        if len(self.checksum) != 64 or any(c not in "0123456789abcdef" for c in self.checksum):
            raise ValidationError({"checksum": "Serve un SHA-256 esadecimale minuscolo"})
        if not isinstance(self.runtime_parameters, dict):
            raise ValidationError({"runtime_parameters": "Serve un oggetto JSON"})
        try:
            self.runtime_parameters = validate_runtime_parameters(
                self.runtime, self.runtime_parameters
            )
        except (KeyError, PydanticValidationError) as error:
            raise ValidationError({"runtime_parameters": str(error)}) from error
        if not isinstance(self.supported_languages, list) or any(
            not isinstance(language, str) or not language.strip()
            for language in self.supported_languages
        ):
            raise ValidationError({"supported_languages": "Serve una lista di codici lingua"})
        if len(self.supported_languages) != len(set(self.supported_languages)):
            raise ValidationError({"supported_languages": "Lingue duplicate"})

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            raise ValidationError("Un modello registrato è immutabile: creare un nuovo record")
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args: object, **kwargs: object) -> tuple[int, dict[str, int]]:
        raise ValidationError("Un modello registrato non si cancella")

    def __str__(self) -> str:
        return f"{self.name} ({self.revision})"


class ModelProfileValidation(models.Model):
    model = models.ForeignKey(
        ModelRecord,
        on_delete=models.PROTECT,
        related_name="profile_validations",
        verbose_name="modello",
    )
    profile = models.ForeignKey(
        HardwareProfile,
        on_delete=models.PROTECT,
        related_name="model_validations",
        verbose_name="profilo",
    )
    measured_vram_mib = models.PositiveIntegerField("VRAM misurata (MiB)", null=True, blank=True)
    benchmark_passed = models.BooleanField("benchmark superato", default=False)
    benchmarked_at = models.DateTimeField("benchmark il", null=True, blank=True)
    license_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="model_license_reviews",
        verbose_name="licenza verificata da",
    )
    license_reviewed_at = models.DateTimeField("licenza verificata il", null=True, blank=True)
    enabled = models.BooleanField("abilitato sul profilo", default=False)
    activated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="model_activations",
        verbose_name="attivato da",
    )
    activated_at = models.DateTimeField("attivato il", null=True, blank=True)

    class Meta:
        verbose_name = "verifica modello su profilo"
        verbose_name_plural = "verifiche modelli su profili"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["model", "profile"], name="unique_model_profile_validation"
            ),
            models.CheckConstraint(
                condition=Q(enabled=False)
                | (
                    Q(benchmark_passed=True)
                    & Q(measured_vram_mib__isnull=False)
                    & Q(benchmarked_at__isnull=False)
                    & Q(license_reviewed_by__isnull=False)
                    & Q(license_reviewed_at__isnull=False)
                    & Q(activated_by__isnull=False)
                    & Q(activated_at__isnull=False)
                ),
                name="model_activation_requires_evidence",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.enabled and (
            not self.benchmark_passed
            or self.measured_vram_mib is None
            or self.benchmarked_at is None
            or self.license_reviewed_by_id is None
            or self.license_reviewed_at is None
            or self.activated_by_id is None
            or self.activated_at is None
        ):
            raise ValidationError("Attivazione possibile solo dopo benchmark e verifica licenza")

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            previous = ModelProfileValidation.objects.get(pk=self.pk)
            if self.model_id != previous.model_id or self.profile_id != previous.profile_id:
                raise ValidationError("Modello e profilo della verifica sono immutabili")
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.model} — {self.profile}"


class PromptVersion(models.Model):
    name = models.SlugField("nome", max_length=120)
    version = models.PositiveIntegerField("versione", validators=[MinValueValidator(1)])
    template = models.TextField("testo")
    checksum = models.CharField("SHA-256", max_length=64, editable=False)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="prompt_versions",
        verbose_name="creato da",
    )
    created_at = models.DateTimeField("creato il", auto_now_add=True)

    class Meta:
        verbose_name = "versione prompt"
        verbose_name_plural = "versioni prompt"
        ordering: ClassVar[list[str]] = ["name", "-version"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["name", "version"], name="unique_prompt_version")
        ]

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            raise ValidationError("Una versione del prompt è immutabile")
        self.checksum = hashlib.sha256(self.template.encode("utf-8")).hexdigest()
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name} v{self.version}"


class ConfigurationSnapshot(models.Model):
    digest = models.CharField("SHA-256", max_length=64, unique=True, editable=False)
    payload = models.JSONField("configurazione")
    created_at = models.DateTimeField("creata il", auto_now_add=True)

    class Meta:
        verbose_name = "snapshot configurazione"
        verbose_name_plural = "snapshot configurazione"

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            raise ValidationError("Uno snapshot di configurazione è immutabile")
        parsed = ConfigurationPayload.model_validate(self.payload)
        self.payload = parsed.model_dump(mode="json")
        self.digest = configuration_digest(parsed)
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.digest


class CoresidentValidation(models.Model):
    snapshot = models.ForeignKey(
        ConfigurationSnapshot, on_delete=models.PROTECT, related_name="coresident_validations"
    )
    gpu_index = models.PositiveIntegerField("indice GPU")
    measured_peak_vram_mib = models.PositiveIntegerField(
        "picco VRAM combinato misurato (MiB)", null=True, blank=True
    )
    benchmark_passed = models.BooleanField("benchmark combinato superato", default=False)
    benchmarked_at = models.DateTimeField("benchmark il", null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True
    )

    class Meta:
        verbose_name = "verifica della convivenza GPU"
        verbose_name_plural = "verifiche della convivenza GPU"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["snapshot", "gpu_index"], name="unique_coresident_validation"
            ),
            models.CheckConstraint(
                condition=Q(benchmark_passed=False)
                | (
                    Q(measured_peak_vram_mib__gt=0)
                    & Q(benchmarked_at__isnull=False)
                    & Q(verified_by__isnull=False)
                ),
                name="coresident_pass_requires_evidence",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        capacities = {
            gpu["device_index"]: gpu["vram_mib"]
            for gpu in self.snapshot.payload["hardware"]["gpus"]
        }
        if self.gpu_index not in capacities:
            raise ValidationError("La GPU non appartiene allo snapshot")
        if self.benchmark_passed and (
            self.snapshot.payload["hardware"]["strategy"] != "coresident"
            or self.measured_peak_vram_mib is None
            or self.measured_peak_vram_mib > capacities[self.gpu_index]
            or self.benchmarked_at is None
            or self.verified_by_id is None
        ):
            raise ValidationError("Benchmark combinato non valido per lo snapshot e la GPU")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)


class SnapshotModel(models.Model):
    snapshot = models.ForeignKey(
        ConfigurationSnapshot,
        on_delete=models.PROTECT,
        related_name="model_references",
        verbose_name="snapshot",
    )
    model = models.ForeignKey(
        ModelRecord,
        on_delete=models.PROTECT,
        related_name="snapshot_references",
        verbose_name="modello",
    )
    role = models.CharField("ruolo", max_length=120)

    class Meta:
        verbose_name = "modello nello snapshot"
        verbose_name_plural = "modelli nello snapshot"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["snapshot", "role"], name="unique_snapshot_model_role")
        ]

    def clean(self) -> None:
        super().clean()
        if self.snapshot_id is None or self.model_id is None:
            return
        payload = ConfigurationPayload.model_validate(self.snapshot.payload)
        selected = payload.models.get(self.role)
        if selected is None or (
            selected.record_id != self.model_id
            or selected.revision != self.model.revision
            or selected.checksum != self.model.checksum
            or selected.runtime != self.model.runtime
            or selected.quantization != (self.model.quantization or None)
            or selected.params != self.model.runtime_parameters
        ):
            raise ValidationError("Il riferimento al modello non corrisponde allo snapshot")

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            raise ValidationError("Un riferimento nello snapshot è immutabile")
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.snapshot.digest}: {self.role}"


class Archive(models.Model):
    name = models.CharField("nome", max_length=200, unique=True)
    mount_path = models.CharField(
        "percorso montato",
        max_length=1024,
        unique=True,
        help_text="Percorso nel container, montato in sola lettura.",
    )
    enabled = models.BooleanField("abilitato", default=True)
    allowed_groups = models.ManyToManyField(
        Group, blank=True, related_name="video_archives", verbose_name="gruppi autorizzati"
    )
    created_at = models.DateTimeField("creato il", auto_now_add=True)

    class Meta:
        verbose_name = "archivio"
        verbose_name_plural = "archivi"

    def clean(self) -> None:
        super().clean()
        root = PurePosixPath("/archives")
        path = PurePosixPath(self.mount_path)
        if (
            not path.is_absolute()
            or ".." in path.parts
            or (path != root and root not in path.parents)
        ):
            raise ValidationError({"mount_path": "Il percorso deve restare nel mount /archives"})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class ArchiveScan(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "In corso"
        COMPLETE = "complete", "Completata"
        FAILED = "failed", "Errore"

    archive = models.ForeignKey(
        Archive, on_delete=models.PROTECT, related_name="scans", verbose_name="archivio"
    )
    status = models.CharField(
        "stato", max_length=16, choices=Status.choices, default=Status.RUNNING
    )
    settings_snapshot = models.JSONField("impostazioni della scansione")
    config_hash = models.CharField("hash configurazione", max_length=64)
    files_seen = models.PositiveBigIntegerField("file visti", default=0)
    probe_errors = models.PositiveBigIntegerField("errori ffprobe", default=0)
    error_code = models.CharField("codice errore", max_length=80, blank=True)
    started_at = models.DateTimeField("iniziata il", auto_now_add=True)
    finished_at = models.DateTimeField("terminata il", null=True, blank=True)

    class Meta:
        verbose_name = "scansione archivio"
        verbose_name_plural = "scansioni archivi"

    def __str__(self) -> str:
        return f"{self.archive}: {self.pk} ({self.status})"


class Video(models.Model):
    archive = models.ForeignKey(
        Archive, on_delete=models.PROTECT, related_name="videos", verbose_name="archivio"
    )
    relative_path = models.CharField("percorso relativo", max_length=2048)
    filename = models.CharField("nome file", max_length=512)
    title = models.CharField("titolo", max_length=512)
    catalog_metadata = models.JSONField("metadati di catalogo", default=dict, blank=True)
    technical_metadata = models.JSONField("metadati tecnici", default=dict, blank=True)
    size_bytes = models.PositiveBigIntegerField("dimensione (byte)", null=True, blank=True)
    modified_ns = models.PositiveBigIntegerField("modifica (ns)", null=True, blank=True)
    edge_checksum = models.CharField("impronta SHA-256", max_length=64, blank=True)
    present = models.BooleanField("presente nell'ultima scansione", default=True)
    probe_error = models.CharField("errore ffprobe", max_length=80, blank=True)
    duplicate_of = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        related_name="duplicates",
        null=True,
        blank=True,
        verbose_name="possibile duplicato di",
    )
    last_seen_scan = models.ForeignKey(
        ArchiveScan,
        on_delete=models.PROTECT,
        related_name="seen_videos",
        null=True,
        blank=True,
        verbose_name="ultima scansione",
    )
    created_at = models.DateTimeField("creato il", auto_now_add=True)
    updated_at = models.DateTimeField("aggiornato il", auto_now=True)

    class Meta:
        verbose_name = "video"
        verbose_name_plural = "video"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["archive", "relative_path"], name="unique_video_archive_path"
            )
        ]

    def clean(self) -> None:
        super().clean()
        parts = self.relative_path.split("/")
        if (
            not self.relative_path
            or self.relative_path.startswith("/")
            or "\\" in self.relative_path
            or any(part in {"", ".", ".."} for part in parts)
        ):
            raise ValidationError({"relative_path": "Il percorso deve restare nell'archivio"})
        if parts[-1] != self.filename:
            raise ValidationError({"filename": "Il nome file deve corrispondere al percorso"})
        if self.duplicate_of_id == self.pk and self.pk is not None:
            raise ValidationError({"duplicate_of": "Un video non può duplicare sé stesso"})

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def file_path(self) -> str:
        return f"{self.archive.mount_path.rstrip('/')}/{self.relative_path}"

    def __str__(self) -> str:
        return self.title


class AnalysisRun(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Bozza"
        RUNNING = "running", "In corso"
        COMPLETE = "complete", "Completata"
        FAILED = "failed", "Errore"

    name = models.CharField("nome", max_length=200)
    trial = models.BooleanField("prova non validata", default=False, editable=False)
    configuration = models.ForeignKey(
        ConfigurationSnapshot,
        on_delete=models.PROTECT,
        related_name="analysis_runs",
        verbose_name="snapshot configurazione",
    )
    status = models.CharField("stato", max_length=16, choices=Status.choices, default=Status.DRAFT)
    published = models.BooleanField("pubblicata", default=False)
    published_at = models.DateTimeField("pubblicata il", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analysis_runs",
        verbose_name="creata da",
    )
    created_at = models.DateTimeField("creata il", auto_now_add=True)
    videos = models.ManyToManyField(Video, through="RunVideo", related_name="analysis_runs")

    class Meta:
        verbose_name = "esecuzione di analisi"
        verbose_name_plural = "esecuzioni di analisi"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["published"],
                condition=Q(published=True),
                name="one_published_analysis_run",
            ),
            models.CheckConstraint(
                condition=Q(published=False) | Q(status="complete"),
                name="published_run_is_complete",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.published and self.status != self.Status.COMPLETE:
            raise ValidationError("Solo una run completata può essere pubblicata")

    def save(self, *args: object, **kwargs: object) -> None:
        if self.pk is not None:
            previous = AnalysisRun.objects.get(pk=self.pk)
            if self.configuration_id != previous.configuration_id:
                raise ValidationError("La configurazione della run è immutabile")
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.name


class RunVideo(models.Model):
    run = models.ForeignKey(AnalysisRun, on_delete=models.PROTECT, related_name="run_videos")
    video = models.ForeignKey(Video, on_delete=models.PROTECT, related_name="run_videos")
    created_at = models.DateTimeField("aggiunto il", auto_now_add=True)

    class Meta:
        verbose_name = "video della run"
        verbose_name_plural = "video della run"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["run", "video"], name="unique_video_in_run")
        ]

    def clean(self) -> None:
        super().clean()
        if self.run_id is not None and self.run.status != AnalysisRun.Status.DRAFT:
            raise ValidationError("I video si selezionano solo quando la run è in bozza")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def delete(self, *args: object, **kwargs: object) -> tuple[int, dict[str, int]]:
        if self.run.status != AnalysisRun.Status.DRAFT:
            raise ValidationError("I video della run non si modificano dopo l'avvio")
        return super().delete(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.run}: {self.video}"


class AnalysisBatch(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "In attesa"
        RUNNING = "running", "In corso"
        COMPLETE = "complete", "Completato"
        WITH_ERRORS = "with_errors", "Completato con errori"
        FAILED = "failed", "Errore"
        PAUSED = "paused", "Sospeso"
        STOPPED = "stopped", "Fermato"

    run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, related_name="batches", verbose_name="run"
    )
    status = models.CharField(
        "stato", max_length=16, choices=Status.choices, default=Status.PENDING
    )
    gpu_index = models.PositiveIntegerField("indice GPU", null=True, blank=True)
    pause_requested = models.BooleanField("sospensione richiesta", default=False)
    stop_requested = models.BooleanField("stop richiesto", default=False)
    cleanup_enabled = models.BooleanField("pulizia temporanei del lotto", null=True, blank=True)
    controller_failures = models.PositiveIntegerField("errori del controllore", default=0)
    controller_error_code = models.CharField("codice errore controllore", max_length=80, blank=True)
    controller_error_message = models.TextField("errore controllore", blank=True)
    controller_retryable = models.BooleanField("errore controllore transitorio", default=False)
    next_retry_at = models.DateTimeField("prossimo tentativo", null=True, blank=True)
    duration_ms = models.PositiveBigIntegerField("durata video totale (ms)", null=True, blank=True)
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)
    created_at = models.DateTimeField("creato il", auto_now_add=True)
    started_at = models.DateTimeField("iniziato il", null=True, blank=True)
    finished_at = models.DateTimeField("terminato il", null=True, blank=True)

    class Meta:
        verbose_name = "lotto di analisi"
        verbose_name_plural = "lotti di analisi"

    def clean(self) -> None:
        super().clean()
        if self.run_id is not None:
            expected = self.run.configuration.digest
            if self.config_hash and self.config_hash != expected:
                raise ValidationError("L'hash del lotto non corrisponde alla run")
            if self.gpu_index is not None:
                configured = {
                    gpu["device_index"]
                    for gpu in self.run.configuration.payload["hardware"]["gpus"]
                }
                if self.gpu_index not in configured:
                    raise ValidationError("La GPU non è presente nello snapshot della run")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"Lotto {self.pk} — {self.run}"


class BatchVideo(models.Model):
    batch = models.ForeignKey(
        AnalysisBatch, on_delete=models.CASCADE, related_name="batch_videos", verbose_name="lotto"
    )
    video = models.ForeignKey(Video, on_delete=models.PROTECT, related_name="batch_videos")
    position = models.PositiveIntegerField("posizione")

    class Meta:
        verbose_name = "video del lotto"
        verbose_name_plural = "video del lotto"
        ordering: ClassVar[list[str]] = ["position"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(fields=["batch", "video"], name="unique_video_in_batch"),
            models.UniqueConstraint(fields=["batch", "position"], name="unique_batch_position"),
        ]

    def clean(self) -> None:
        super().clean()
        if (
            self.batch_id is not None
            and self.video_id is not None
            and not RunVideo.objects.filter(
                run_id=self.batch.run_id, video_id=self.video_id
            ).exists()
        ):
            raise ValidationError("Il video non appartiene alla run del lotto")

    def save(self, *args: object, **kwargs: object) -> None:
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.batch}: {self.video}"


class PipelineStep(models.Model):
    class Name(models.TextChoices):
        INVENTORY = "inventory", "Inventario"
        PREPROCESSING = "preprocessing", "Preprocessing"
        AUDIO = "audio", "Audio"
        TRANSCRIPT_EMBEDDING = "transcript_embedding", "Embedding trascrizioni"
        VISUAL = "visual", "Visiva"
        VISUAL_EMBEDDING = "visual_embedding", "Embedding descrizioni"
        INDEXED = "indexed", "Indicizzato"
        CLEANUP = "cleanup", "Pulizia temporanei"

    class Status(models.TextChoices):
        PENDING = "pending", "In attesa"
        RUNNING = "running", "In corso"
        COMPLETE = "complete", "Completato"
        FAILED = "failed", "Errore"
        SKIPPED = "skipped", "Saltato"

    run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, related_name="pipeline_steps", verbose_name="run"
    )
    video = models.ForeignKey(
        Video, on_delete=models.PROTECT, related_name="pipeline_steps", verbose_name="video"
    )
    batch = models.ForeignKey(
        AnalysisBatch,
        on_delete=models.PROTECT,
        related_name="pipeline_steps",
        null=True,
        blank=True,
        verbose_name="lotto",
    )
    name = models.CharField("passo", max_length=32, choices=Name.choices)
    unit_key = models.CharField("unità", max_length=160, default="video")
    status = models.CharField(
        "stato", max_length=16, choices=Status.choices, default=Status.PENDING
    )
    attempts = models.PositiveIntegerField("tentativi", default=0)
    retryable = models.BooleanField("errore transitorio", default=False)
    next_retry_at = models.DateTimeField("prossimo tentativo", null=True, blank=True)
    error_code = models.CharField("codice errore", max_length=80, blank=True)
    error_message = models.TextField("errore", blank=True)
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)
    started_at = models.DateTimeField("iniziato il", null=True, blank=True)
    finished_at = models.DateTimeField("terminato il", null=True, blank=True)
    updated_at = models.DateTimeField("aggiornato il", auto_now=True)

    class Meta:
        verbose_name = "passo pipeline"
        verbose_name_plural = "passi pipeline"
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["run", "video", "name", "unit_key"], name="unique_pipeline_unit"
            )
        ]

    def clean(self) -> None:
        super().clean()
        if self.run_id is None or self.video_id is None:
            return
        if not RunVideo.objects.filter(run_id=self.run_id, video_id=self.video_id).exists():
            raise ValidationError("Il video non appartiene alla run")
        if self.batch_id is not None and self.batch.run_id != self.run_id:
            raise ValidationError("Il lotto appartiene a un'altra run")
        if self.config_hash and self.config_hash != self.run.configuration.digest:
            raise ValidationError("L'hash del passo non corrisponde alla run")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.name}: {self.video}"


class Scene(models.Model):
    run = models.ForeignKey(AnalysisRun, on_delete=models.PROTECT, related_name="scenes")
    video = models.ForeignKey(Video, on_delete=models.PROTECT, related_name="scenes")
    position = models.PositiveIntegerField("posizione")
    start_ms = models.PositiveBigIntegerField("inizio (ms)")
    end_ms = models.PositiveBigIntegerField("fine (ms)")
    representative_frame = models.CharField("fotogramma rappresentativo", max_length=2048)
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)
    description = models.TextField("descrizione", blank=True)
    structured_description = models.JSONField("descrizione strutturata", default=dict, blank=True)
    embedding = VectorField(dimensions=EMBEDDING_DIMENSION, null=True, blank=True)
    embedding_model = models.ForeignKey(
        ModelRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="embedded_scenes"
    )
    search_document = models.GeneratedField(
        expression=SearchVector("description", config="public.chevede_italian"),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    class Meta:
        verbose_name = "scena"
        verbose_name_plural = "scene"
        ordering: ClassVar[list[str]] = ["position"]
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_document"], name="scene_search_gin"),
            HnswIndex(
                fields=["embedding"], name="scene_embedding_hnsw", opclasses=["vector_cosine_ops"]
            ),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["run", "video", "position"], name="unique_scene_position"
            ),
            models.CheckConstraint(
                condition=Q(end_ms__gt=models.F("start_ms")), name="scene_positive_duration"
            ),
        ]

    def clean(self) -> None:
        super().clean()
        frame = PurePosixPath(self.representative_frame)
        if frame.is_absolute() or ".." in frame.parts or not frame.parts:
            raise ValidationError(
                {"representative_frame": "Serve un percorso relativo all'area di lavoro"}
            )
        if self.run_id is not None and self.video_id is not None:
            if not RunVideo.objects.filter(run_id=self.run_id, video_id=self.video_id).exists():
                raise ValidationError("Il video non appartiene alla run")
            if self.config_hash and self.config_hash != self.run.configuration.digest:
                raise ValidationError("L'hash della scena non corrisponde alla run")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.video}: {self.start_ms}–{self.end_ms} ms"


class TranscriptChunk(models.Model):
    run = models.ForeignKey(AnalysisRun, on_delete=models.PROTECT, related_name="transcript_chunks")
    video = models.ForeignKey(Video, on_delete=models.PROTECT, related_name="transcript_chunks")
    position = models.PositiveIntegerField("posizione")
    start_ms = models.PositiveBigIntegerField("inizio (ms)")
    end_ms = models.PositiveBigIntegerField("fine (ms)")
    text = models.TextField("testo")
    speakers = models.JSONField("voci", default=list, blank=True)
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)
    embedding = VectorField(dimensions=EMBEDDING_DIMENSION, null=True, blank=True)
    embedding_model = models.ForeignKey(
        ModelRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="embedded_chunks"
    )
    search_document = models.GeneratedField(
        expression=SearchVector("text", config="public.chevede_italian"),
        output_field=SearchVectorField(),
        db_persist=True,
    )

    class Meta:
        verbose_name = "blocco di trascrizione"
        verbose_name_plural = "blocchi di trascrizione"
        ordering: ClassVar[list[str]] = ["position"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["run", "video", "position"], name="unique_transcript_chunk"
            ),
            models.CheckConstraint(
                condition=Q(end_ms__gt=models.F("start_ms")), name="chunk_positive_duration"
            ),
        ]
        indexes: ClassVar[list[models.Index]] = [
            GinIndex(fields=["search_document"], name="chunk_search_gin"),
            HnswIndex(
                fields=["embedding"], name="chunk_embedding_hnsw", opclasses=["vector_cosine_ops"]
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if not RunVideo.objects.filter(run_id=self.run_id, video_id=self.video_id).exists():
            raise ValidationError("Il video non appartiene alla run")
        if self.config_hash != self.run.configuration.digest:
            raise ValidationError("L'hash del blocco non corrisponde alla run")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)


class TranscriptSegment(models.Model):
    run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, related_name="transcript_segments"
    )
    video = models.ForeignKey(Video, on_delete=models.PROTECT, related_name="transcript_segments")
    chunk = models.ForeignKey(
        TranscriptChunk, on_delete=models.CASCADE, related_name="segments", null=True, blank=True
    )
    position = models.PositiveIntegerField("posizione")
    start_ms = models.PositiveBigIntegerField("inizio (ms)")
    end_ms = models.PositiveBigIntegerField("fine (ms)")
    text = models.TextField("testo")
    speaker = models.CharField("voce", max_length=80, blank=True)
    confidence = models.FloatField("confidenza")
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)

    class Meta:
        verbose_name = "segmento di trascrizione"
        verbose_name_plural = "segmenti di trascrizione"
        ordering: ClassVar[list[str]] = ["position"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["run", "video", "position"], name="unique_transcript_segment"
            ),
            models.CheckConstraint(
                condition=Q(end_ms__gt=models.F("start_ms")), name="segment_positive_duration"
            ),
            models.CheckConstraint(
                condition=Q(confidence__gte=0, confidence__lte=1), name="segment_confidence_range"
            ),
        ]

    def clean(self) -> None:
        super().clean()
        from chevede.core.transcript_processing import SpeakerSegment

        try:
            SpeakerSegment(
                start_ms=self.start_ms,
                end_ms=self.end_ms,
                text=self.text,
                speaker=self.speaker,
                confidence=self.confidence,
            )
        except PydanticValidationError as error:
            raise ValidationError(str(error)) from error
        if not RunVideo.objects.filter(run_id=self.run_id, video_id=self.video_id).exists():
            raise ValidationError("Il video non appartiene alla run")
        if self.config_hash != self.run.configuration.digest:
            raise ValidationError("L'hash del segmento non corrisponde alla run")
        if self.chunk_id is not None and (
            self.chunk.run_id != self.run_id
            or self.chunk.video_id != self.video_id
            or self.start_ms < self.chunk.start_ms
            or self.end_ms > self.chunk.end_ms
        ):
            raise ValidationError("Il segmento non appartiene al blocco indicato")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)


class Conversation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations"
    )
    title = models.CharField("titolo", max_length=200, blank=True)
    created_at = models.DateTimeField("creata il", auto_now_add=True)
    updated_at = models.DateTimeField("aggiornata il", auto_now=True)

    class Meta:
        verbose_name = "conversazione"
        verbose_name_plural = "conversazioni"
        ordering: ClassVar[list[str]] = ["-updated_at"]


class ChatTurn(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "In corso"
        COMPLETE = "complete", "Completato"
        FAILED = "failed", "Errore"

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="turns")
    request_id = models.UUIDField("richiesta", default=uuid.uuid4)
    question = models.TextField("domanda")
    status = models.CharField(
        "stato", max_length=16, choices=Status.choices, default=Status.PENDING
    )
    run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, null=True, blank=True, related_name="chat_turns"
    )
    config_hash = models.CharField("hash configurazione", max_length=64, blank=True, editable=False)
    plan = models.JSONField("piano", default=dict, blank=True)
    settings_snapshot = models.JSONField("configurazione della richiesta", default=dict, blank=True)
    results = models.JSONField("risultati", default=list, blank=True)
    widenings = models.JSONField("allargamenti", default=list, blank=True)
    reduced_mode = models.BooleanField("modalità ridotta", default=False)
    latency_ms = models.PositiveBigIntegerField("latenza (ms)", null=True, blank=True)
    error_message = models.TextField("errore", blank=True)
    created_at = models.DateTimeField("creato il", auto_now_add=True)
    finished_at = models.DateTimeField("terminato il", null=True, blank=True)

    class Meta:
        verbose_name = "domanda in chat"
        verbose_name_plural = "domande in chat"
        ordering: ClassVar[list[str]] = ["created_at", "pk"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["conversation", "request_id"], name="unique_chat_request"
            ),
        ]


class Correction(models.Model):
    class Target(models.TextChoices):
        VIDEO = "video", "Video"
        SCENE = "scene", "Scena"
        TRANSCRIPT = "transcript", "Trascrizione"

    run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, related_name="corrections", verbose_name="run"
    )
    video = models.ForeignKey(
        Video, on_delete=models.PROTECT, related_name="corrections", verbose_name="video"
    )
    target_type = models.CharField("tipo dato", max_length=16, choices=Target.choices)
    target_id = models.PositiveBigIntegerField("ID dato", null=True, blank=True)
    field_name = models.CharField("campo", max_length=160)
    previous_value = models.JSONField("valore precedente", null=True, blank=True)
    new_value = models.JSONField("valore nuovo")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="video_corrections",
        verbose_name="autore",
    )
    config_hash = models.CharField("hash configurazione", max_length=64, editable=False)
    created_at = models.DateTimeField("creata il", auto_now_add=True)

    class Meta:
        verbose_name = "correzione"
        verbose_name_plural = "correzioni"

    def clean(self) -> None:
        super().clean()
        if (
            self.run_id is not None
            and self.video_id is not None
            and not RunVideo.objects.filter(run_id=self.run_id, video_id=self.video_id).exists()
        ):
            raise ValidationError("Il video non appartiene alla run")
        if self.config_hash and self.config_hash != self.run.configuration.digest:
            raise ValidationError("L'hash della correzione non corrisponde alla run")
        if self.target_type == self.Target.VIDEO and self.target_id is not None:
            raise ValidationError("Una correzione al video non richiede ID dato")
        if self.target_type != self.Target.VIDEO and self.target_id is None:
            raise ValidationError("La correzione richiede l'ID del dato")

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.config_hash:
            self.config_hash = self.run.configuration.digest
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.target_type}:{self.field_name} — {self.video}"
