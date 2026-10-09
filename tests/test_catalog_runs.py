import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from chevede.core.configuration_service import (
    build_configuration_payload,
    get_configuration_snapshot,
)
from chevede.core.models import (
    AnalysisBatch,
    AnalysisRun,
    Archive,
    BatchVideo,
    Correction,
    HardwareProfile,
    PipelineStep,
    PromptVersion,
    RunVideo,
    Video,
)
from chevede.core.run_service import create_analysis_run, publish_analysis_run


@pytest.mark.django_db
def test_video_paths_remain_inside_read_only_archive_mount() -> None:
    with pytest.raises(ValidationError, match="/archives"):
        Archive.objects.create(name="errato", mount_path="/work/video")
    archive = Archive.objects.create(name="prova", mount_path="/archives/prova")
    with pytest.raises(ValidationError, match="nell'archivio"):
        Video.objects.create(
            archive=archive,
            relative_path="../fuori.mp4",
            filename="fuori.mp4",
            title="Fuori",
        )
    video = Video.objects.create(
        archive=archive,
        relative_path="interviste/uno.mp4",
        filename="uno.mp4",
        title="Intervista uno",
    )
    assert video.file_path == "/archives/prova/interviste/uno.mp4"


@pytest.mark.django_db
def test_only_completed_run_is_published_and_snapshot_is_fixed() -> None:
    profile = HardwareProfile.objects.create(name="test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    archive = Archive.objects.create(name="prova", mount_path="/archives/prova")
    video = Video.objects.create(
        archive=archive, relative_path="video.mp4", filename="video.mp4", title="Video"
    )
    first = create_analysis_run(
        "prima", profile, model_records={}, prompt_versions={}, video_ids=[video.pk]
    )
    new_prompt = PromptVersion.objects.create(name="visual", version=1, template="Describe")
    second = create_analysis_run(
        "seconda",
        profile,
        model_records={},
        prompt_versions={"visual": new_prompt},
        video_ids=[video.pk],
    )
    assert first.configuration_id == snapshot.pk
    assert second.configuration_id != first.configuration_id

    with pytest.raises(ValidationError, match="duplicati"):
        create_analysis_run(
            "errata", profile, model_records={}, prompt_versions={}, video_ids=[video.pk, video.pk]
        )
    assert AnalysisRun.objects.count() == 2

    with pytest.raises(ValidationError, match="completata"):
        publish_analysis_run(first.pk)
    first.status = AnalysisRun.Status.COMPLETE
    first.save()
    with pytest.raises(ValidationError, match="indicizzati"):
        publish_analysis_run(first.pk)
    PipelineStep.objects.create(
        run=first, video=video, name=PipelineStep.Name.INDEXED, status=PipelineStep.Status.COMPLETE
    )
    failed_step = PipelineStep.objects.create(
        run=first, video=video, name=PipelineStep.Name.VISUAL, status=PipelineStep.Status.FAILED
    )
    with pytest.raises(ValidationError, match="in errore"):
        publish_analysis_run(first.pk)
    assert not AnalysisRun.objects.filter(pk=first.pk, published=True).exists()
    failed_step.status = PipelineStep.Status.COMPLETE
    failed_step.save()
    publish_analysis_run(first.pk)
    assert AnalysisRun.objects.get(pk=first.pk).published

    second.status = AnalysisRun.Status.COMPLETE
    second.save()
    PipelineStep.objects.create(
        run=second, video=video, name=PipelineStep.Name.INDEXED, status=PipelineStep.Status.COMPLETE
    )
    publish_analysis_run(second.pk)
    first.refresh_from_db()
    second.refresh_from_db()
    assert not first.published
    assert second.published
    assert AnalysisRun.objects.filter(published=True).count() == 1

    other_profile = HardwareProfile.objects.create(name="altro")
    other_snapshot = get_configuration_snapshot(
        build_configuration_payload(other_profile, model_records={}, prompt_versions={})
    )
    second.configuration = other_snapshot
    with pytest.raises(ValidationError, match="immutabile"):
        second.save()


@pytest.mark.django_db
def test_batch_steps_and_corrections_keep_run_and_config_hash() -> None:
    profile = HardwareProfile.objects.create(name="test")
    snapshot = get_configuration_snapshot(
        build_configuration_payload(profile, model_records={}, prompt_versions={})
    )
    archive = Archive.objects.create(name="prova", mount_path="/archives/prova")
    videos = [
        Video.objects.create(
            archive=archive,
            relative_path=f"video-{index}.mp4",
            filename=f"video-{index}.mp4",
            title=f"Video {index}",
        )
        for index in range(2)
    ]
    run = AnalysisRun.objects.create(name="run", configuration=snapshot)
    for video in videos:
        RunVideo.objects.create(run=run, video=video)
    run.status = AnalysisRun.Status.RUNNING
    run.save()
    with pytest.raises(ValidationError, match="GPU"):
        AnalysisBatch.objects.create(run=run, gpu_index=0)
    with pytest.raises(ValidationError, match="non si modificano"):
        RunVideo.objects.get(run=run, video=videos[0]).delete()
    batch = AnalysisBatch.objects.create(run=run)
    BatchVideo.objects.create(batch=batch, video=videos[0], position=0)
    BatchVideo.objects.create(batch=batch, video=videos[1], position=1)
    assert batch.config_hash == snapshot.digest

    failed = PipelineStep.objects.create(
        run=run,
        batch=batch,
        video=videos[0],
        name=PipelineStep.Name.AUDIO,
        status=PipelineStep.Status.FAILED,
        error_code="bad_media",
    )
    completed = PipelineStep.objects.create(
        run=run,
        batch=batch,
        video=videos[1],
        name=PipelineStep.Name.AUDIO,
        status=PipelineStep.Status.COMPLETE,
    )
    assert failed.config_hash == completed.config_hash == snapshot.digest
    with pytest.raises(ValidationError):
        PipelineStep.objects.create(run=run, video=videos[0], name=PipelineStep.Name.AUDIO)

    author = get_user_model().objects.create_user(username="editor", password="local-test-only")
    correction = Correction.objects.create(
        run=run,
        video=videos[0],
        target_type=Correction.Target.VIDEO,
        field_name="title",
        previous_value="Video 0",
        new_value="Titolo corretto",
        author=author,
    )
    assert correction.config_hash == snapshot.digest
