"""Il discovery Django importa il solo modulo di confine jobs."""

from chevede.jobs.tasks import probe_gpu_job, probe_job

__all__ = ["probe_gpu_job", "probe_job"]
