from celery import shared_task
from django_app.apps.controlpanel.models import ScanJob
from celery.signals import task_prerun
from django.utils.timezone import now
from django.db.models import F, Value, TextField
from django.db.models.functions import Concat, Coalesce
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)


@task_prerun.connect
def mark_job_as_running(sender=None, kwargs=None, **_):
    scan_id = kwargs.get('scan_id')
    if scan_id:
        try:
            ScanJob.objects.filter(scan_id=scan_id).update(
                status="running",
                started_at=now(),
                finished_at=None,
                last_activity=now(),
            )
        except ScanJob.DoesNotExist:
            pass


def _set_current_step(scan_id, step_name):
    if not scan_id:
        return
    try:
        job = ScanJob.objects.get(scan_id=scan_id)
        job.current_step = step_name
        job.last_activity = now()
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
            ),
            last_activity=now(),
        )
    except Exception as e:
        logger.warning(f"_append_log failed for {scan_id}: {e}")


def run_and_log(scan_id, command, timeout=14400):
    import subprocess
    import threading
    import time
    _append_log(scan_id, f"$ {command}")
    try:
        proc = subprocess.Popen(
            ["bash", "-c", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        lines = []

        def read_output():
            for line in iter(proc.stdout.readline, ""):
                line = line.rstrip("\n\r")
                lines.append(line)
                _append_log(scan_id, line)

        reader = threading.Thread(target=read_output, daemon=True)
        reader.start()

        def heartbeat():
            while proc.poll() is None:
                try:
                    ScanJob.objects.filter(scan_id=scan_id).update(last_activity=now())
                except Exception:
                    pass
                time.sleep(60)

        th = threading.Thread(target=heartbeat, daemon=True)
        th.start()

        proc.wait(timeout=timeout)
        reader.join(timeout=5)

        if proc.returncode != 0:
            _append_log(scan_id, "[FAILED]")
            return False
        return lines
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        _append_log(scan_id, f"[TIMEOUT after {timeout}s]")
        return False
    except Exception as e:
        _append_log(scan_id, f"[ERROR: {e}]")
        return False


@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def on_job_finish(self, results, scan_id):
    try:
        job = ScanJob.objects.get(scan_id=scan_id)
        if job.status != "running":
            return
        failed = False
        try:
            results_list = results if isinstance(results, list) else [results]
            for r in results_list:
                if isinstance(r, dict):
                    if r.get("status") == "failed":
                        failed = True
                    elif "exc_type" in r:
                        failed = True
                elif isinstance(r, Exception):
                    failed = True
        except Exception:
            failed = True
        job.status = "failed" if failed else "success"
        job.finished_at = now()
        job.current_step = "finished"
        job.save()
        _append_log(scan_id, f"[job {job.status}] finished at {job.finished_at}")
        _process_next_queued_job(job.program_id)
    except ScanJob.DoesNotExist:
        pass
    except Exception as e:
        logger.error(f"on_job_finish error for {scan_id}: {e}", exc_info=True)
        try:
            ScanJob.objects.filter(scan_id=scan_id, status="running").update(status="failed", finished_at=now(), current_step="error")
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


@shared_task
def on_task_error(task_id, scan_id):
    """Log a task error without changing job status (retry may still succeed)."""
    _append_log(scan_id, f"[ERROR] Task {task_id} failed in chain — retrying")


@shared_task
def rescue_stuck_jobs():
    """Periodic check:
    - mark running jobs with no activity for >2 hours as failed
    - re-dispatch queued jobs whose dispatch was lost (worker died after ack),
      i.e. the head of a program's queued queue sitting queued for >3h
    """
    from django_app.apps.controlpanel.models import GlobalSetting
    from django_app.apps.controlpanel.tasks.broker import queue_job

    now_ = now()
    count = 0

    cutoff = now_ - timedelta(hours=2)
    last = Coalesce(F("last_activity"), F("started_at"))
    stuck = ScanJob.objects.filter(status="running").annotate(last=last).filter(last__lt=cutoff)
    for job in stuck:
        end = now()
        last_ts = job.last_activity or job.started_at
        idle = timedelta(seconds=0)
        if last_ts:
            idle = end - last_ts
        _append_log(job.scan_id, f"[RESCUE] job idle for {idle.total_seconds() / 3600:.1f}h — marking failed")
        ScanJob.objects.filter(scan_id=job.scan_id).update(
            status="failed",
            finished_at=end,
            current_step="rescued (no activity >2h)",
        )
        _process_next_queued_job(job.program_id)
        count += 1

    max_active = int(GlobalSetting.get("max_active_jobs", 1))
    running_count = ScanJob.objects.filter(status="running").count()

    if running_count < max_active:
        queued_cutoff = now_ - timedelta(hours=3)
        heads = {}
        for job in ScanJob.objects.filter(status="queued").order_by("-scan_type", "scheduled_time"):
            heads.setdefault(str(job.program_id), job)
        for job in heads.values():
            last_ts = job.last_activity
            previously_attempted = last_ts and last_ts >= queued_cutoff
            if job.created_at >= queued_cutoff or previously_attempted:
                continue
            try:
                queue_job(job=job, run_at=0)
                ScanJob.objects.filter(scan_id=job.scan_id).update(last_activity=now_)
                _append_log(job.scan_id, "[RESCUE] queued >3h, slot free — re-dispatching")
                count += 1
            except Exception as e:
                logger.error(f"rescue_stuck_jobs: re-dispatch failed for {job.scan_id}: {e}")
                ScanJob.objects.filter(scan_id=job.scan_id).update(
                    status="failed",
                    finished_at=now_,
                    current_step="rescued (queued >3h, dispatch failed)",
                )
                count += 1

    if count:
        logger.warning(f"rescue_stuck_jobs: rescued {count} stuck job(s)")
    return count
