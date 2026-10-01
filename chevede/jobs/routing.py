"""La famiglia gpu usa una sotto-coda e un lock per indice fisico."""

from collections.abc import Mapping


def gpu_queue_name(gpu_index: int) -> str:
    if type(gpu_index) is not int or gpu_index < 0:
        raise ValueError("L'indice GPU deve essere un intero non negativo")
    return f"gpu:{gpu_index}"


def worker_queues(environment: Mapping[str, str]) -> list[str]:
    queues = [name.strip() for name in environment["CHEVEDE_WORKER_QUEUES"].split(",")]
    if not queues or "" in queues or len(set(queues)) != len(queues):
        raise ValueError("CHEVEDE_WORKER_QUEUES deve elencare code non vuote e univoche")
    gpu = [name for name in queues if name == "gpu" or name.startswith("gpu:")]
    if not gpu:
        return queues
    if len(queues) != 1:
        raise ValueError("Il worker GPU deve servire solo la propria sotto-coda")
    visible = environment.get("CUDA_VISIBLE_DEVICES", "").strip()
    if not visible.isdecimal():
        raise ValueError("Il worker GPU richiede un solo indice fisico in CUDA_VISIBLE_DEVICES")
    queue = gpu_queue_name(int(visible))
    if queues[0] not in {"gpu", queue}:
        raise ValueError("La sotto-coda non corrisponde alla GPU visibile")
    return [queue]
