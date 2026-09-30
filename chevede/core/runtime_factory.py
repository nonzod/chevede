"""Runtime selezionati dai riferimenti della run; embedding delle domande su CPU."""

from collections import OrderedDict
from pathlib import Path
from threading import RLock
from typing import Literal, cast

from chevede.adapters.loading import RuntimeSettings, load_local_adapter
from chevede.adapters.runtime import LocalAdapter, SentenceTransformersAdapter
from chevede.core.embedding_schema import EMBEDDING_DIMENSION
from chevede.core.models import AnalysisRun, ModelRecord, SnapshotModel, SystemSetting
from chevede.core.search import QueryEmbeddings, SearchUnavailable

_cache: OrderedDict[int, SentenceTransformersAdapter] = OrderedDict()
_cache_lock = RLock()
_cache_capacity: int | None = None


def runtime_settings() -> RuntimeSettings:
    values = dict(SystemSetting.objects.values_list("key", "value"))
    return RuntimeSettings(
        cpu_threads=values["asr_cpu_threads"],
        asr_workers=values["asr_runtime_workers"],
        embedding_batch_size=values["embedding_batch_size"],
        embedding_dimension=EMBEDDING_DIMENSION,
    )


def model_for_run(run: AnalysisRun, role: str) -> ModelRecord:
    reference = run.configuration.model_references.select_related("model", "snapshot").get(
        role=role
    )
    reference.clean()
    return reference.model


def adapter_for_run(run: AnalysisRun, role: str, device: str) -> LocalAdapter:
    record = model_for_run(run, role)
    if record.runtime not in {"faster_whisper", "pyannote", "sentence_transformers"}:
        raise ValueError("Il ruolo non corrisponde a un runtime locale")
    return load_local_adapter(
        path=Path(record.local_path),
        runtime=cast(
            Literal["faster_whisper", "pyannote", "sentence_transformers"], record.runtime
        ),
        device=device,
        quantization=record.quantization,
        parameters=record.runtime_parameters,
        settings=runtime_settings(),
    )


def query_embeddings_for_run(run: AnalysisRun) -> QueryEmbeddings:
    try:
        record = model_for_run(run, "embedding")
    except SnapshotModel.DoesNotExist as error:
        raise SearchUnavailable("La run pubblicata non ha un modello embedding") from error
    if record.type != ModelRecord.Type.EMBEDDING:
        raise SearchUnavailable("Il ruolo embedding della run non è valido")

    def encode(texts: list[str]) -> list[list[float]]:
        global _cache_capacity
        with _cache_lock:
            if _cache_capacity is None:
                _cache_capacity = int(
                    SystemSetting.objects.get(key="web_embedding_cache_models").value
                )
            if record.pk not in _cache:
                adapter = adapter_for_run(run, "embedding", "cpu")
                if not isinstance(adapter, SentenceTransformersAdapter):
                    raise SearchUnavailable("Adattatore embedding non valido")
                _cache[record.pk] = adapter
            _cache.move_to_end(record.pk)
            while len(_cache) > _cache_capacity:
                _, previous = _cache.popitem(last=False)
                previous.unload()
            _cache[record.pk].batch_size = int(
                SystemSetting.objects.get(key="embedding_batch_size").value
            )
            return _cache[record.pk].embed_queries(texts, "cpu")

    return QueryEmbeddings(record.pk, encode)
