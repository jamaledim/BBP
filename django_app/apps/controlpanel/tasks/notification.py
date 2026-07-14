from celery import shared_task
from django_app.apps.controlpanel.models import ScanJob
from celery.signals import task_prerun
from django.utils.timezone import now
from django.db.models import F, Value, TextField
from django.db.models.functions import Concat, Coalesce
import logging

logger = logging.getLogger(__name__)


@task_prerun.connect
def mark_job_as_running(sender=None, kwargs=None, **_):
    scan_id = kwargs.get('scan_id')
    if scan_id:
        try:
            job = ScanJob.objects.get(scan_id=scan_id)
            job.status = "running"
            job.started_at = now()
            job.save()
        except ScanJob.DoesNotExist:
            pass


def _set_current_step(scan_id, step_name):
    if not scan_id:
        return
    try:
        job = ScanJob.objects.get(scan_id=scan_id)
        job.current_step = step_name
        job.save()
    except Exception as e:
        logger.warning(f"_set_current_step failed for {scan_id}: {e}")


def _append_log(scan_id, text):
    if not scan_id or not text:
        return
    import re
    text = re.sub(r'\x1b\[[0-9;]*m', '', text)
    try:
        ScanJob.objects.filter(scan_id=scan_id).update(
            log_output=Concat(
                Coalesce(F("log_output"), Value(""), output_field=TextField()),
                Value(text + "\n"),
                output_field=TextField(),
            )
        )
    except Exception as e:
        logger.warning(f"_append_log failed for {scan_id}: {e}")


def run_and_log(scan_id, command, timeout=14400):
    from bbpanel_watch.utils import run_command_in_bash
    _append_log(scan_id, f"$ {command}")
    result = run_command_in_bash(command, timeout=timeout)
    if result is False:
        _append_log(scan_id, "[FAILED]")
        return False
    output = result if isinstance(result, str) else "\n".join(result[:200])
    _append_log(scan_id, output)
    return result


@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def on_job_finish(self, results, scan_id):
    try:
        job = ScanJob.objects.get(scan_id=scan_id)
        try:
            failed = any(
                isinstance(r, dict) and r.get("status") == "failed"
                for r in (results if isinstance(results, list) else [results])
            )
            job.status = "failed" if failed else "success"
        except Exception:
            job.status = "failed"
        job.finished_at = now()
        job.current_step = "finished"
        job.save()
        _process_next_queued_job(job.program_id)
    except ScanJob.DoesNotExist:
        pass
    except Exception as e:
        logger.error(f"on_job_finish error for {scan_id}: {e}", exc_info=True)
        try:
            ScanJob.objects.filter(scan_id=scan_id).update(status="failed", finished_at=now(), current_step="error")
        except Exception:
            pass


def _process_next_queued_job(program_id):
    active = ScanJob.objects.filter(status="running").count()
    if active > 0:
        return

    next_job = ScanJob.objects.filter(
        program_id=program_id,
        status="queued"
    ).order_by("-scan_type", "scheduled_time").first()

    if next_job:
        from django_app.apps.controlpanel.tasks.broker import queue_job
        try:
            queue_job(job=next_job, run_at=0)
            return
        except Exception as e:
            logger.error(f"Failed to start queued job {next_job.scan_id}: {e}")

    try:
        from django_app.apps.bughound.models import BughoundLog
        bh_next = BughoundLog.objects.filter(status="queued").order_by("created_at").first()
        if bh_next:
            from django_app.apps.bughound.tasks.bughound_fetch import bughound_fetch
            bughound_fetch.delay()
            bh_next.delete()
    except Exception as e:
        logger.error(f"Failed to start queued BugHound fetch: {e}")
