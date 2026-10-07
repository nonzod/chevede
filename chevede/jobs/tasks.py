from chevede.jobs import CPU_QUEUE, GPU_QUEUE, MAINTENANCE_QUEUE, app
from chevede.jobs.routing import gpu_queue_name


@app.task(queue=MAINTENANCE_QUEUE)
def retry_stalled_jobs(timestamp: int = 0) -> dict[str, int]:
    from chevede.jobs.recovery import recover_stalled_jobs

    return recover_stalled_jobs()


@app.task(queue=CPU_QUEUE)
def probe_job(marker: str) -> str:
    return marker


def enqueue_probe(marker: str) -> None:
    probe_job.defer(marker=marker)


@app.task(queue=CPU_QUEUE)
def build_batch(run_id: int) -> int | None:
    from chevede.core.batching import build_next_batch

    batch = build_next_batch(run_id)
    return batch.pk if batch is not None else None


def enqueue_build_batch(run_id: int) -> int:
    if isinstance(run_id, bool) or run_id <= 0:
        raise ValueError("L'ID della run deve essere positivo")
    return build_batch.configure(lock=f"batch-build:{run_id}").defer(run_id=run_id)


@app.task(queue=GPU_QUEUE)
def probe_gpu_job(gpu_index: int, marker: str) -> str:
    """Job finto per verificare routing e lock senza caricare modelli."""
    return f"{gpu_index}:{marker}"


def enqueue_gpu_probe(gpu_index: int, marker: str) -> int:
    if isinstance(gpu_index, bool) or gpu_index < 0:
        raise ValueError("L'indice GPU deve essere un intero non negativo")
    return probe_gpu_job.configure(queue=gpu_queue_name(gpu_index), lock=f"gpu:{gpu_index}").defer(
        gpu_index=gpu_index, marker=marker
    )


@app.task(queue=GPU_QUEUE)
def run_batch(batch_id: int, gpu_index: int) -> dict[str, object]:
    import os

    from chevede.core.batch_execution import execute_batch
    from chevede.core.batch_runtime import ManagedBatchRuntime
    from chevede.core.models import AnalysisBatch

    batch = AnalysisBatch.objects.select_related("run__configuration").get(pk=batch_id)
    if batch.status in {AnalysisBatch.Status.COMPLETE, AnalysisBatch.Status.WITH_ERRORS}:
        return {"batch_id": batch_id, "status": batch.status}
    if os.environ.get("CUDA_VISIBLE_DEVICES", "").strip() != str(gpu_index):
        raise ValueError("Il job non corrisponde alla GPU isolata del worker")
    runtime = ManagedBatchRuntime(batch, gpu_index)
    result = execute_batch(batch_id, gpu_index, runtime)
    response: dict[str, object] = {"batch_id": batch_id, "status": result.status}
    if result.next_retry_at is not None:
        response["retry_job_id"] = run_batch.configure(
            queue=gpu_queue_name(gpu_index),
            lock=f"gpu:{gpu_index}",
            schedule_at=result.next_retry_at,
        ).defer(batch_id=batch_id, gpu_index=gpu_index)
    return response


def enqueue_run_batch(batch_id: int, gpu_index: int) -> int:
    from django.db import transaction

    from chevede.core.models import AnalysisBatch

    queue = gpu_queue_name(gpu_index)
    with transaction.atomic():
        batch = AnalysisBatch.objects.select_for_update().get(pk=batch_id)
        if batch.gpu_index is not None and batch.gpu_index != gpu_index:
            raise ValueError("Il lotto è già assegnato a un'altra GPU")
        batch.gpu_index = gpu_index
        batch.save()
        return run_batch.configure(queue=queue, lock=queue).defer(
            batch_id=batch_id, gpu_index=gpu_index
        )


@app.task(queue=MAINTENANCE_QUEUE)
def import_local_model(payload: dict[str, object]) -> int:
    from chevede.core.model_import import LocalModelImport, register_local_model

    request = LocalModelImport.model_validate(payload)
    record = register_local_model(request)
    assert record.pk is not None
    return record.pk


def enqueue_local_model_import(payload: dict[str, object]) -> int:
    from chevede.core.model_import import LocalModelImport

    request = LocalModelImport.model_validate(payload)
    return import_local_model.configure(lock=f"model-import:{request.folder}").defer(
        payload=request.model_dump(mode="json")
    )


@app.task(queue=MAINTENANCE_QUEUE)
def import_huggingface_model(payload: dict[str, object]) -> int:
    from chevede.core.hf_import import HuggingFaceModelImport
    from chevede.core.hf_import import import_huggingface_model as do_import

    request = HuggingFaceModelImport.model_validate(payload)
    record = do_import(request)
    assert record.pk is not None
    return record.pk


def enqueue_huggingface_model_import(payload: dict[str, object]) -> int:
    from chevede.core.hf_import import HuggingFaceModelImport

    request = HuggingFaceModelImport.model_validate(payload)
    return import_huggingface_model.configure(lock=f"model-import:{request.folder}").defer(
        payload=request.model_dump(mode="json")
    )


@app.task(queue=CPU_QUEUE)
def scan_archives(archive_id: int) -> dict[str, object]:
    from chevede.core.inventory import scan_archive

    scan = scan_archive(archive_id)
    return {
        "scan_id": scan.pk,
        "status": scan.status,
        "files_seen": scan.files_seen,
        "probe_errors": scan.probe_errors,
    }


def enqueue_archive_scan(archive_id: int) -> int:
    if isinstance(archive_id, bool) or archive_id <= 0:
        raise ValueError("L'ID dell'archivio deve essere positivo")
    return scan_archives.configure(lock=f"archive:{archive_id}").defer(archive_id=archive_id)


@app.task(queue=CPU_QUEUE)
def preprocess_video_audio(run_id: int, video_id: int) -> dict[str, object]:
    from chevede.core.models import PipelineStep, SystemSetting
    from chevede.core.preprocessing import RETRYABLE_PREPROCESS_ERRORS, preprocess_audio

    step = preprocess_audio(run_id, video_id)
    result: dict[str, object] = {
        "step_id": step.pk,
        "status": step.status,
        "error_code": step.error_code,
    }
    retry_limit = SystemSetting.objects.get(key="retry_max_attempts").value
    if (
        step.status == PipelineStep.Status.FAILED
        and step.error_code in RETRYABLE_PREPROCESS_ERRORS
        and step.attempts < retry_limit
    ):
        initial = SystemSetting.objects.get(key="retry_backoff_initial_seconds").value
        maximum = SystemSetting.objects.get(key="retry_backoff_max_seconds").value
        delay = min(initial * 2 ** (step.attempts - 1), maximum)
        retry_id = preprocess_video_audio.configure(
            lock=f"preprocess:{run_id}:{video_id}", schedule_in={"seconds": delay}
        ).defer(run_id=run_id, video_id=video_id)
        result["retry_job_id"] = retry_id
    return result


def enqueue_preprocess_video_audio(run_id: int, video_id: int) -> int:
    if any(isinstance(value, bool) or value <= 0 for value in (run_id, video_id)):
        raise ValueError("Gli ID della run e del video devono essere positivi")
    return preprocess_video_audio.configure(lock=f"preprocess:{run_id}:{video_id}").defer(
        run_id=run_id, video_id=video_id
    )


@app.task(queue=CPU_QUEUE)
def preprocess_video(run_id: int, video_id: int) -> dict[str, object]:
    from chevede.core.models import PipelineStep, SystemSetting
    from chevede.core.preprocessing import RETRYABLE_PREPROCESS_ERRORS, preprocess_audio
    from chevede.core.scene_preprocessing import RETRYABLE_SCENE_ERRORS, preprocess_scenes

    audio = preprocess_audio(run_id, video_id)
    scenes = preprocess_scenes(run_id, video_id)
    result: dict[str, object] = {
        "audio_step_id": audio.pk,
        "audio_status": audio.status,
        "scene_step_id": scenes.pk,
        "scene_status": scenes.status,
    }
    retry_limit = SystemSetting.objects.get(key="retry_max_attempts").value
    retryable = [
        step
        for step, codes in (
            (audio, RETRYABLE_PREPROCESS_ERRORS),
            (scenes, RETRYABLE_SCENE_ERRORS),
        )
        if step.status == PipelineStep.Status.FAILED
        and step.error_code in codes
        and step.attempts < retry_limit
    ]
    if retryable:
        initial = SystemSetting.objects.get(key="retry_backoff_initial_seconds").value
        maximum = SystemSetting.objects.get(key="retry_backoff_max_seconds").value
        attempt = max(step.attempts for step in retryable)
        delay = min(initial * 2 ** min(attempt - 1, maximum.bit_length()), maximum)
        result["retry_job_id"] = preprocess_video.configure(
            lock=f"preprocess:{run_id}:{video_id}", schedule_in={"seconds": delay}
        ).defer(run_id=run_id, video_id=video_id)
    return result


def enqueue_preprocess_video(run_id: int, video_id: int) -> int:
    if any(isinstance(value, bool) or value <= 0 for value in (run_id, video_id)):
        raise ValueError("Gli ID della run e del video devono essere positivi")
    return preprocess_video.configure(lock=f"preprocess:{run_id}:{video_id}").defer(
        run_id=run_id, video_id=video_id
    )
