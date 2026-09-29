"""Unico confine per la coda PostgreSQL."""

from procrastinate.contrib.django import app

CPU_QUEUE = "cpu"
GPU_QUEUE = "gpu"
MAINTENANCE_QUEUE = "maintenance"

__all__ = ["CPU_QUEUE", "GPU_QUEUE", "MAINTENANCE_QUEUE", "app"]
