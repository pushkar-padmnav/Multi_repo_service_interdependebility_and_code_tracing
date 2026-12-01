"""Trace worker: runs queued traces from Postgres, one at a time.

Used by the `worker` container (WORKER_MODE=external): the web container only queues a trace,
and this process claims it with SELECT ... FOR UPDATE SKIP LOCKED, so several workers can share one database.

    python -m app.worker
"""
import logging
import socket
import time

from sqlalchemy import select, text

from . import pipeline
from .db import Base, SessionLocal, engine
from .models import Trace

POLL_SEC = 3
WORKER_ID = socket.gethostname()   # the container id; stays the same when the container restarts
log = logging.getLogger("mri.worker")


def claim():
    with SessionLocal() as db:
        t = db.scalars(select(Trace).where(Trace.status == "queued").order_by(Trace.id)
                       .with_for_update(skip_locked=True).limit(1)).first()
        if not t: return None
        t.status = "running"; t.step = "Starting"
        t.options = {**(t.options or {}), "worker": WORKER_ID}
        db.commit()
        opts = t.options or {}
        return t.id, t.project_id, opts.get("sources", []), t.mode, bool(opts.get("reuse_wikis", True))


def recover():
    """A trace this worker left 'running' means it died mid-run: mark it failed so it can be started again.
    Traces held by other workers (docker compose --scale worker=N) are left alone."""
    with SessionLocal() as db:
        for t in db.scalars(select(Trace).where(Trace.status == "running")):
            if (t.options or {}).get("worker") not in (None, WORKER_ID): continue
            t.status, t.log = "failed", (t.log or "") + "Interrupted: the worker restarted during this trace.\n"
        db.commit()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE traces ADD COLUMN IF NOT EXISTS options JSONB DEFAULT '{}'::jsonb"))
    recover()
    log.info("worker ready, polling every %ss", POLL_SEC)
    while True:
        try:
            job = claim()
        except Exception as e:          # database not ready yet, etc.
            log.warning("claim failed: %s", e); time.sleep(POLL_SEC * 2); continue
        if not job:
            time.sleep(POLL_SEC); continue
        tid, pid, sources, mode, reuse = job
        log.info("running trace %s (project %s, %s)", tid, pid, mode)
        pipeline.run_trace(tid, pid, sources, mode, reuse)
        log.info("trace %s finished", tid)


if __name__ == "__main__":
    main()
