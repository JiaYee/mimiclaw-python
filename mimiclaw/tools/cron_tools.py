"""Cron tools: add, list, remove (replaces tools/tool_cron.c)."""

import json
import logging
import time

from mimiclaw.config import CHAN_TERMINAL, CHAN_WEBSOCKET
from mimiclaw.cron.service import CronJob, add_job, list_jobs, remove_job

logger = logging.getLogger(__name__)


def cron_add_execute(input_json: str) -> str:
    """Add cron job. Input: {name, schedule_type, message, channel?, chat_id?, ...}."""
    try:
        data = json.loads(input_json)
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    name = data.get("name")
    schedule_type = data.get("schedule_type")
    message = data.get("message")

    if not name or not schedule_type or not message:
        return "Error: missing required fields (name, schedule_type, message)"
    if not message.strip():
        return "Error: message must not be empty"

    job = CronJob(
        id="",
        name=name[:31],
        enabled=True,
        kind="every",
        message=message[:255],
        channel=data.get("channel", ""),
        chat_id=data.get("chat_id", ""),
    )

    if job.channel in (CHAN_TERMINAL, CHAN_WEBSOCKET) and (not job.chat_id or job.chat_id == "cron"):
        return "Error: cron_add with channel='terminal' or 'websocket' requires a valid chat_id"

    if schedule_type == "every":
        job.kind = "every"
        interval = data.get("interval_s")
        if interval is None or not isinstance(interval, (int, float)) or interval <= 0:
            return "Error: 'every' schedule requires positive 'interval_s'"
        job.interval_s = int(interval)
        job.delete_after_run = False
    elif schedule_type == "at":
        job.kind = "at"
        at_epoch = data.get("at_epoch")
        if at_epoch is None or not isinstance(at_epoch, (int, float)):
            return "Error: 'at' schedule requires 'at_epoch' (unix timestamp)"
        job.at_epoch = int(at_epoch)
        now = int(time.time())
        if job.at_epoch <= now:
            return f"Error: at_epoch {job.at_epoch} is in the past (now={now})"
        job.delete_after_run = data.get("delete_after_run", True)
    else:
        return "Error: schedule_type must be 'every' or 'at'"

    try:
        add_job(job)
    except RuntimeError as e:
        return f"Error: {e}"

    if job.kind == "every":
        return f"OK: Added recurring job '{job.name}' (id={job.id}), runs every {job.interval_s} seconds. Next run at epoch {job.next_run}."
    return f"OK: Added one-shot job '{job.name}' (id={job.id}), fires at epoch {job.at_epoch}." + (
        " Will be deleted after firing." if job.delete_after_run else ""
    )


def cron_list_execute(input_json: str) -> str:
    """List cron jobs. Input: {}."""
    jobs = list_jobs()
    if not jobs:
        return "No cron jobs scheduled."
    lines = [f"Scheduled jobs ({len(jobs)}):"]
    for i, j in enumerate(jobs, 1):
        if j.kind == "every":
            lines.append(
                f"  {i}. [{j.id}] \"{j.name}\" — every {j.interval_s}s, "
                f"{'enabled' if j.enabled else 'disabled'}, next={j.next_run}, last={j.last_run}, ch={j.channel}:{j.chat_id}"
            )
        else:
            lines.append(
                f"  {i}. [{j.id}] \"{j.name}\" — at {j.at_epoch}, "
                f"{'enabled' if j.enabled else 'disabled'}, last={j.last_run}, ch={j.channel}:{j.chat_id}"
                + (" (auto-delete)" if j.delete_after_run else "")
            )
    return "\n".join(lines)


def cron_remove_execute(input_json: str) -> str:
    """Remove cron job. Input: {job_id}."""
    try:
        data = json.loads(input_json)
        job_id = data.get("job_id", "")
    except json.JSONDecodeError:
        return "Error: invalid JSON input"

    if not job_id:
        return "Error: missing 'job_id' field"

    if remove_job(job_id):
        return f"OK: Removed cron job {job_id}"
    return f"Error: job '{job_id}' not found"
