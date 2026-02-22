"""Cron scheduler service (replaces cron/cron_service.c)."""

import asyncio
import json
import logging
import random
import string
import time
from dataclasses import dataclass, field
from pathlib import Path

from mimiclaw.bus import MimiMsg, push_inbound
from mimiclaw.config import CHAN_SYSTEM, CRON_FILE, CRON_MAX_JOBS, CRON_CHECK_INTERVAL_SEC

logger = logging.getLogger(__name__)

_jobs: list["CronJob"] = []
_task: "asyncio.Task | None" = None


@dataclass
class CronJob:
    id: str
    name: str
    enabled: bool
    kind: str  # "every" | "at"
    interval_s: int = 0
    at_epoch: int = 0
    message: str = ""
    channel: str = CHAN_SYSTEM
    chat_id: str = "cron"
    last_run: int = 0
    next_run: int = 0
    delete_after_run: bool = False


def _generate_id() -> str:
    return "".join(random.choices(string.hexdigits[:16], k=8))


def _sanitize_destination(job: CronJob) -> None:
    """Ensure channel/chat_id are valid."""
    if not job.channel:
        job.channel = CHAN_SYSTEM
    if job.channel in ("telegram",) and (not job.chat_id or job.chat_id == "cron"):
        logger.warning("Cron job %s has invalid telegram chat_id, fallback to system:cron", job.id)
        job.channel = CHAN_SYSTEM
        job.chat_id = "cron"
    elif not job.chat_id:
        job.chat_id = "cron"


def _load_jobs() -> None:
    global _jobs
    _jobs = []
    if not CRON_FILE.exists():
        logger.info("No cron file found, starting fresh")
        return
    try:
        data = json.loads(CRON_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        logger.warning("Failed to parse cron JSON: %s", e)
        return
    arr = data.get("jobs", [])
    for item in arr:
        job = CronJob(
            id=item.get("id", _generate_id()),
            name=item.get("name", ""),
            enabled=item.get("enabled", True),
            kind=item.get("kind", "every"),
            interval_s=item.get("interval_s", 0),
            at_epoch=item.get("at_epoch", 0),
            message=item.get("message", ""),
            channel=item.get("channel", CHAN_SYSTEM),
            chat_id=item.get("chat_id", "cron"),
            last_run=item.get("last_run", 0),
            next_run=item.get("next_run", 0),
            delete_after_run=item.get("delete_after_run", False),
        )
        if job.name and job.message:
            _sanitize_destination(job)
            _jobs.append(job)
    logger.info("Loaded %d cron jobs", len(_jobs))


def _save_jobs() -> None:
    CRON_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "jobs": [
            {
                "id": j.id,
                "name": j.name,
                "enabled": j.enabled,
                "kind": j.kind,
                "interval_s": j.interval_s,
                "at_epoch": j.at_epoch,
                "message": j.message,
                "channel": j.channel,
                "chat_id": j.chat_id,
                "last_run": j.last_run,
                "next_run": j.next_run,
                "delete_after_run": j.delete_after_run,
            }
            for j in _jobs
        ]
    }
    CRON_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


async def _process_due_jobs() -> None:
    now = int(time.time())
    changed = False
    to_remove = []

    for i, job in enumerate(_jobs):
        if not job.enabled or job.next_run <= 0 or job.next_run > now:
            continue
        logger.info("Cron job firing: %s (%s)", job.name, job.id)
        msg = MimiMsg(channel=job.channel, chat_id=job.chat_id, content=job.message)
        await push_inbound(msg)
        job.last_run = now

        if job.kind == "at":
            if job.delete_after_run:
                to_remove.append(i)
            else:
                job.enabled = False
                job.next_run = 0
        else:
            job.next_run = now + job.interval_s
        changed = True

    for i in reversed(to_remove):
        _jobs.pop(i)
    if changed:
        _save_jobs()


async def _cron_loop() -> None:
    while True:
        await asyncio.sleep(CRON_CHECK_INTERVAL_SEC)
        await _process_due_jobs()


def init() -> None:
    """Initialize cron service."""
    _load_jobs()
    logger.info("Cron service initialized")


async def start() -> None:
    """Start cron background task."""
    global _task
    if _task:
        logger.warning("Cron task already running")
        return
    now = int(time.time())
    for job in _jobs:
        if job.enabled and job.next_run <= 0:
            if job.kind == "every":
                job.next_run = now + job.interval_s
            elif job.kind == "at" and job.at_epoch > now:
                job.next_run = job.at_epoch
    _task = asyncio.create_task(_cron_loop())
    logger.info("Cron service started (%d jobs, check every %ds)", len(_jobs), CRON_CHECK_INTERVAL_SEC)


def stop() -> None:
    """Stop cron task."""
    global _task
    if _task:
        _task.cancel()
        _task = None
        logger.info("Cron service stopped")


def add_job(job: CronJob) -> None:
    """Add a new cron job. Id will be generated."""
    if len(_jobs) >= CRON_MAX_JOBS:
        raise RuntimeError("Max cron jobs reached")
    job.id = _generate_id()
    _sanitize_destination(job)
    job.enabled = True
    job.last_run = 0
    now = int(time.time())
    if job.kind == "every":
        job.next_run = now + job.interval_s
    elif job.kind == "at":
        if job.at_epoch > now:
            job.next_run = job.at_epoch
        else:
            job.next_run = 0
            job.enabled = False
    _jobs.append(job)
    _save_jobs()
    logger.info("Added cron job: %s (%s)", job.name, job.id)


def remove_job(job_id: str) -> bool:
    """Remove cron job by ID. Returns True if found."""
    for i, j in enumerate(_jobs):
        if j.id == job_id:
            _jobs.pop(i)
            _save_jobs()
            logger.info("Removed cron job: %s", job_id)
            return True
    return False


def list_jobs() -> list[CronJob]:
    """Return all cron jobs."""
    return list(_jobs)
