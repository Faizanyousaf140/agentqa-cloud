import logging
from contextlib import contextmanager

from django.db import connections
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import connect
from psycopg.rows import dict_row

logger = logging.getLogger(__name__)


@contextmanager
def open_checkpoints(alias="default"):
    options = connections[alias].get_connection_params()
    options.pop("cursor_factory", None)
    options.update(autocommit=True, prepare_threshold=0, row_factory=dict_row)
    with connect(**options) as connection:
        yield connection, PostgresSaver(connection)


def clear_checkpoint(run_id, alias="default") -> None:
    try:
        with open_checkpoints(alias) as (_, saver):
            saver.delete_thread(str(run_id))
    except Exception:
        logger.exception("Could not remove workflow checkpoint for run %s", run_id)
