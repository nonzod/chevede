"""Costruzione del client dai riferimenti immutabili della run."""

from chevede.adapters.vllm import GenerationSettings, JsonTransport, VllmClient, post_json
from chevede.core.configuration import ConfigurationPayload
from chevede.core.models import AnalysisRun, ModelRecord, PromptVersion, SystemSetting


def client_for_run(
    run: AnalysisRun,
    role: str,
    *,
    transport: JsonTransport = post_json,
    base_url: str | None = None,
) -> VllmClient:
    payload = ConfigurationPayload.model_validate(run.configuration.payload)
    selected = payload.models[role]
    prompt = payload.prompts[role]
    record = run.configuration.model_references.get(role=role).model
    if (
        record.pk != selected.record_id
        or record.checksum != selected.checksum
        or record.revision != selected.revision
        or selected.runtime != "vllm"
        or record.runtime != ModelRecord.Runtime.VLLM
        or record.type not in {ModelRecord.Type.VLM, ModelRecord.Type.LLM}
    ):
        raise ValueError("Il ruolo non corrisponde a un modello vLLM della run")
    template = PromptVersion.objects.get(
        pk=prompt.record_id, version=prompt.version, checksum=prompt.checksum
    )
    generation = GenerationSettings(
        temperature=payload.settings["vllm_generation_temperature"].value,
        max_tokens=payload.settings["vllm_generation_max_tokens"].value,
    )
    visual_limit = payload.settings.get("vllm_visual_array_max_items")
    return VllmClient(
        base_url=base_url or SystemSetting.objects.get(key="vllm_api_base_url").value,
        model=record.local_path,
        system_prompt=template.template,
        generation=generation,
        timeout_seconds=lambda: float(
            SystemSetting.objects.get(key="vllm_request_timeout_seconds").value
        ),
        transport=transport,
        visual_array_max_items=visual_limit.value if visual_limit is not None else None,
    )
