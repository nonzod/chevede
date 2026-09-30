"""Checkpointer LangGraph sullo stesso PostgreSQL dell'applicazione."""

from collections.abc import Iterator
from contextlib import contextmanager

from django.db import connection
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.conninfo import make_conninfo


@contextmanager
def chat_checkpointer() -> Iterator[PostgresSaver]:
    database = connection.settings_dict
    conninfo = make_conninfo(
        dbname=database["NAME"],
        user=database["USER"],
        password=database["PASSWORD"],
        host=database["HOST"],
        port=database["PORT"],
    )
    with PostgresSaver.from_conn_string(conninfo) as saver:
        yield saver
