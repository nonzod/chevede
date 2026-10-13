"""Configurazione di avvio. I parametri operativi versionati arriveranno in M02."""

import os
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

BASE_DIR = Path(__file__).resolve().parent.parent

# LangGraph e pyannote portano client di telemetria transitivi: il progetto
# resta locale e non abilita tracing LLM o esportazione di metriche esterne.
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["PYANNOTE_METRICS_ENABLED"] = "0"
os.environ["OTEL_SDK_DISABLED"] = "true"


class BootstrapSettings(BaseModel):
    secret_key: str = Field(min_length=32)
    database_name: str = Field(min_length=1)
    database_user: str = Field(min_length=1)
    database_password: str = Field(min_length=1)
    database_host: str = Field(min_length=1)
    database_port: int = Field(default=5432, ge=1, le=65535)
    allowed_hosts: list[str] = Field(min_length=1)
    csrf_trusted_origins: list[str]
    work_dir: Path
    debug: bool = False


try:
    bootstrap = BootstrapSettings.model_validate(
        {
            "secret_key": os.environ["DJANGO_SECRET_KEY"],
            "database_name": os.environ["POSTGRES_DB"],
            "database_user": os.environ["POSTGRES_USER"],
            "database_password": os.environ["POSTGRES_PASSWORD"],
            "database_host": os.environ.get("POSTGRES_HOST", "postgres"),
            "database_port": os.environ.get("POSTGRES_PORT", "5432"),
            "allowed_hosts": os.environ.get(
                "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,multivac.tail60df09.ts.net"
            ).split(","),
            "csrf_trusted_origins": [
                origin.strip()
                for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
                if origin.strip()
            ],
            "work_dir": os.environ.get("CHEVEDE_WORK_DIR", "/work"),
            "debug": os.environ.get("DJANGO_DEBUG", "false").lower() == "true",
        }
    )
except (KeyError, ValidationError) as exc:
    raise RuntimeError("Configurazione di avvio mancante o non valida") from exc

SECRET_KEY = bootstrap.secret_key
DEBUG = bootstrap.debug
ALLOWED_HOSTS = bootstrap.allowed_hosts
CSRF_TRUSTED_ORIGINS = bootstrap.csrf_trusted_origins
WORK_DIR = bootstrap.work_dir
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": bootstrap.database_name,
        "USER": bootstrap.database_user,
        "PASSWORD": bootstrap.database_password,
        "HOST": bootstrap.database_host,
        "PORT": bootstrap.database_port,
    }
}
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "procrastinate.contrib.django",
    "chevede.core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "chevede.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "chevede.wsgi.application"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "it"
LOGIN_REDIRECT_URL = "chat"
TIME_ZONE = "Europe/Rome"
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "chevede.logging.JsonFormatter"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "json"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.server": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
