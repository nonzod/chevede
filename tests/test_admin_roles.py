import json

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.utils import timezone

from chevede.core import admin as core_admin
from chevede.core.admin import AnalysisRunAdmin, ModelProfileValidationAdmin, ModelRecordAdmin
from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    AnalysisRun,
    Archive,
    HardwareProfile,
    ModelProfileValidation,
    ModelRecord,
    PipelineStep,
    RunVideo,
    Video,
)


@pytest.mark.django_db
def test_only_admin_can_approve_and_activate_model(monkeypatch: pytest.MonkeyPatch) -> None:
    admin_user = get_user_model().objects.create_superuser(
        username="admin", password="test-password", email="admin@example.test"
    )
    staff = get_user_model().objects.create_user(username="staff", is_staff=True)
    model = ModelRecord.objects.create(
        name="Test",
        type=ModelRecord.Type.ASR,
        runtime=ModelRecord.Runtime.FASTER_WHISPER,
        local_path="/models/admin-test",
        revision="one",
        checksum="a" * 64,
        license_name="Test license",
        runtime_parameters={"vad_filter": True},
    )
    profile = HardwareProfile.objects.create(name="test")
    validation = ModelProfileValidation.objects.create(
        model=model,
        profile=profile,
        measured_vram_mib=100,
        benchmark_passed=True,
        benchmarked_at=timezone.now(),
    )
    model_admin = ModelProfileValidationAdmin(ModelProfileValidation, AdminSite())
    monkeypatch.setattr(model_admin, "message_user", lambda *args, **kwargs: None)
    request = RequestFactory().post("/admin/")
    request.user = staff
    assert not model_admin.has_change_permission(request)
    with pytest.raises(ValidationError, match="amministratore"):
        model_admin.approve_license(request, ModelProfileValidation.objects.all())
    request.user = admin_user
    assert model_admin.has_change_permission(request)
    model_admin.approve_license(request, ModelProfileValidation.objects.all())
    model_admin.activate_model(request, ModelProfileValidation.objects.all())
    validation.refresh_from_db()
    assert validation.enabled
    assert validation.license_reviewed_by_id == admin_user.pk
    assert validation.activated_by_id == admin_user.pk


@pytest.mark.django_db
def test_only_admin_can_publish_run(monkeypatch: pytest.MonkeyPatch) -> None:
    admin_user = get_user_model().objects.create_superuser(
        username="admin", password="test-password", email="admin@example.test"
    )
    staff = get_user_model().objects.create_user(username="staff", is_staff=True)
    profile = HardwareProfile.objects.create(name="publish-test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    archive = Archive.objects.create(name="test", mount_path="/archives/test")
    video = Video.objects.create(
        archive=archive, relative_path="video.mp4", filename="video.mp4", title="Video"
    )
    run = AnalysisRun.objects.create(name="test", configuration=snapshot)
    RunVideo.objects.create(run=run, video=video)
    run.status = AnalysisRun.Status.COMPLETE
    run.save()
    PipelineStep.objects.create(
        run=run,
        video=video,
        name=PipelineStep.Name.INDEXED,
        status=PipelineStep.Status.COMPLETE,
    )
    run_admin = AnalysisRunAdmin(AnalysisRun, AdminSite())
    monkeypatch.setattr(run_admin, "message_user", lambda *args, **kwargs: None)
    request = RequestFactory().post("/admin/")
    request.user = staff
    assert not run_admin.has_change_permission(request)
    with pytest.raises(ValidationError, match="amministratore"):
        run_admin.publish_selected(request, AnalysisRun.objects.all())
    request.user = admin_user
    run_admin.publish_selected(request, AnalysisRun.objects.all())
    run.refresh_from_db()
    assert run.published


@pytest.mark.django_db
def test_only_admin_can_enqueue_local_model_from_admin(monkeypatch: pytest.MonkeyPatch) -> None:
    admin_user = get_user_model().objects.create_superuser(
        username="admin", password="test-password", email="admin@example.test"
    )
    staff = get_user_model().objects.create_user(username="staff", is_staff=True)
    model_admin = ModelRecordAdmin(ModelRecord, AdminSite())
    monkeypatch.setattr(model_admin, "message_user", lambda *args, **kwargs: None)
    queued: list[dict[str, object]] = []

    def enqueue(payload: dict[str, object]) -> int:
        queued.append(payload)
        return 17

    monkeypatch.setattr(core_admin, "enqueue_local_model_import", enqueue)
    metadata = {
        "name": "Test",
        "type": "asr",
        "runtime": "faster_whisper",
        "folder": "test",
        "revision": "one",
        "license_name": "Test license",
    }
    request = RequestFactory().post(
        "/admin/core/modelrecord/import-local/", {"metadata": json.dumps(metadata)}
    )
    request.user = staff
    from django.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        model_admin.import_local_view(request)
    request.user = admin_user
    response = model_admin.import_local_view(request)
    assert response.status_code == 302
    assert queued[0]["folder"] == "test"
    get_request = RequestFactory().get("/admin/core/modelrecord/import-local/")
    get_request.user = admin_user
    page = model_admin.import_local_view(get_request)
    assert page.status_code == 200
    assert b"Importa un modello locale" in page.content


@pytest.mark.django_db
def test_only_admin_can_enqueue_huggingface_model(monkeypatch: pytest.MonkeyPatch) -> None:
    admin_user = get_user_model().objects.create_superuser(
        username="hf-admin", password="test-password", email="hf-admin@example.test"
    )
    staff = get_user_model().objects.create_user(username="hf-staff", is_staff=True)
    model_admin = ModelRecordAdmin(ModelRecord, AdminSite())
    monkeypatch.setattr(model_admin, "message_user", lambda *args, **kwargs: None)
    queued: list[dict[str, object]] = []

    def enqueue(payload: dict[str, object]) -> int:
        queued.append(payload)
        return 18

    monkeypatch.setattr(core_admin, "enqueue_huggingface_model_import", enqueue)
    metadata = {
        "repo_id": "example/model",
        "requested_revision": "main",
        "name": "Test",
        "type": "asr",
        "runtime": "faster_whisper",
        "folder": "test-hf",
        "license_name": "Test license",
    }
    request = RequestFactory().post(
        "/admin/core/modelrecord/import-huggingface/", {"metadata": json.dumps(metadata)}
    )
    request.user = staff
    from django.core.exceptions import PermissionDenied

    with pytest.raises(PermissionDenied):
        model_admin.import_huggingface_view(request)
    request.user = admin_user
    response = model_admin.import_huggingface_view(request)
    assert response.status_code == 302
    assert queued[0]["repo_id"] == "example/model"
