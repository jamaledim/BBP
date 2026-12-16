import logging
from datetime import timedelta

from celery import shared_task
from django.utils.timezone import now

logger = logging.getLogger(__name__)

LOG_TRUNCATE_BYTES = 100 * 1024  # keep last 100KB per log_output


@shared_task
def cleanup_all():
    report = {}

    _cleanup_watch_logs(report)
    _cleanup_bughound_logs(report)
    _cleanup_sessions(report)
    _clear_old_job_logs(report)
    _truncate_logs(report)

    logger.info(f"cleanup_all complete: {report}")
    return report


def _clear_old_job_logs(report):
    """ScanJob.log_output — blank log text older than 30 days. Job rows kept intact."""
    from django_app.apps.controlpanel.models import ScanJob

    age = now() - timedelta(days=30)
    qs = ScanJob.objects.filter(created_at__lt=age).exclude(log_output="")
    count = qs.count()
    if count:
        qs.update(log_output="")
    report["old_job_logs_cleared"] = count


def _cleanup_watch_logs(report):
    """WatchFreshLog — pure run history, no actual watch data. Keep 7 days."""
    from django_app.apps.controlpanel.models import WatchFreshLog

    age = now() - timedelta(days=7)
    qs = WatchFreshLog.objects.filter(ran_at__lt=age)
    count = qs.count()
    qs.delete()
    report["watchfresh_log_deleted"] = count


def _cleanup_bughound_logs(report):
    """BughoundLog — pure fetch stdout, no actual platform data. Keep 30 days."""
    from django_app.apps.bughound.models import BughoundLog

    age = now() - timedelta(days=30)
    qs = BughoundLog.objects.filter(created_at__lt=age)
    count = qs.count()
    qs.delete()
    report["bughound_log_deleted"] = count


def _cleanup_sessions(report):
    """Expired Django sessions — safe to purge."""
    from django.contrib.sessions.models import Session

    age = now() - timedelta(days=30)
    qs = Session.objects.filter(expire_date__lt=age)
    count = qs.count()
    qs.delete()
    report["sessions_deleted"] = count


def _truncate_logs(report):
    """Truncate oversized ScanJob log_output. Never removes the job itself."""
    from django_app.apps.controlpanel.models import ScanJob
    from django.db.models.functions import Length

    threshold = LOG_TRUNCATE_BYTES
    qs = ScanJob.objects.annotate(log_len=Length("log_output")).filter(log_len__gt=threshold)
    count = qs.count()
    for job in qs.iterator():
        job.log_output = job.log_output[-threshold:]
        job.save(update_fields=["log_output"])
    report["logs_truncated"] = count
