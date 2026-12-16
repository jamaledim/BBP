from django.db import models
from django.core.exceptions import ValidationError
from django.utils.timezone import now

import uuid

class ScanJob(models.Model):
    SCAN_TYPES = [
        ('subdomain_enum', 'Subdomain Enumeration'),
        ('live_subdomain', 'Live Subdomain Discovery'),
        ('http_service', 'HTTP Service Discovery'),
    ]    
    # finished_at started_at 
    scan_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program_id = models.CharField(max_length=100)
    scheduled_time = models.DateTimeField()
    triggered_by = models.CharField(max_length=50, default="auto")  # 'auto' or 'manual'
    status = models.CharField(max_length=20, choices=[
        ('queued', 'Queued'),
        ('running', 'Running'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ("unknown", "Unknown")
    ], default='queued')
    scan_type = models.CharField(max_length=50, choices=SCAN_TYPES)
    scan_parameters = models.JSONField(blank=True, null=True)
    current_step = models.CharField(max_length=100, blank=True, null=True)
    log_output = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(blank=True, null=True)
    finished_at = models.DateTimeField(blank=True, null=True)
    last_activity = models.DateTimeField(blank=True, null=True)
    
    class Meta:
        abstract = False

    def json(self):
        return {
            "scan_id": str(self.scan_id),
            "program_id": self.program_id,
            "scheduled_time": self.scheduled_time,
            "triggered_by": self.triggered_by,
            "status": self.status,
            "scan_type": self.scan_type,
            "scan_parameters": self.scan_parameters,
            "current_step": self.current_step,
            "log_output": self.log_output,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "last_activity": self.last_activity
        }

    def __str__(self):
        return f"{self.program_id} - {self.status}"
    
    
    
class ScanResult(models.Model):
    scan_job = models.ForeignKey(to=ScanJob ,on_delete=models.CASCADE)
    status = models.CharField(
        max_length=20,
        choices=[
            ('success', 'Success'),
            ('partial', 'Partial Success'),
            ('failure', 'Failure'),
        ],
        default='success'
    )
    result_data = models.JSONField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"Result for ScanJob {self.scan_job.id} - {self.status}"


class GlobalSetting(models.Model):
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField()

    def __str__(self):
        return f"{self.key} = {self.value}"

    @classmethod
    def get(cls, key, default=None):
        try:
            return cls.objects.get(key=key).value
        except cls.DoesNotExist:
            return default

    @classmethod
    def set(cls, key, value):
        obj, _ = cls.objects.update_or_create(key=key, defaults={"value": str(value)})
        return obj


class WatchFreshConfig(models.Model):
    JOB_TYPES = [
        ("live", "Watch Fresh Live"),
        ("http", "Watch Fresh HTTP"),
    ]
    MODES = [
        ("auto", "Automatic"),
        ("manual", "Manual"),
    ]
    STATUSES = [
        ("active", "Active"),
        ("paused", "Paused"),
        ("disabled", "Disabled"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    program_id = models.CharField(max_length=100)
    job_type = models.CharField(max_length=10, choices=JOB_TYPES)
    mode = models.CharField(max_length=10, choices=MODES, default="auto")
    status = models.CharField(max_length=10, choices=STATUSES, default="active")

    interval_minutes = models.IntegerField(default=60)
    max_per_run = models.IntegerField(default=500)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_cursor = models.CharField(max_length=100, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ("program_id", "job_type")

    def __str__(self):
        return f"{self.program_id} - {self.get_job_type_display()} ({self.get_mode_display()})"

    def is_due(self):
        if not self.last_run_at:
            return True
        delta_seconds = (now() - self.last_run_at).total_seconds()
        return delta_seconds >= self.interval_minutes * 60

    def is_expired_cursor(self):
        if not self.last_cursor or not self.last_run_at:
            return False
        return (now() - self.last_run_at).total_seconds() > 86400


class WatchFreshTarget(models.Model):
    STATUSES = [
        ("active", "Active"),
        ("paused", "Paused"),
        ("expired", "Expired"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    config = models.ForeignKey(WatchFreshConfig, on_delete=models.CASCADE, related_name="targets")
    value = models.CharField(max_length=255)
    interval_minutes = models.IntegerField(null=True, blank=True)
    last_checked_at = models.DateTimeField(null=True, blank=True)
    last_status = models.CharField(max_length=20, null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default="active")
    discovered_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.value} ({self.status})"

    def effective_interval(self):
        return self.interval_minutes or self.config.interval_minutes

    def is_due(self):
        if not self.last_checked_at:
            return True
        delta_seconds = (now() - self.last_checked_at).total_seconds()
        return delta_seconds >= self.effective_interval() * 60

    def is_expired(self):
        if not self.discovered_at:
            return False
        return (now() - self.discovered_at).total_seconds() > 86400


class WatchFreshLog(models.Model):
    config = models.ForeignKey(WatchFreshConfig, on_delete=models.CASCADE, related_name="logs")
    mode = models.CharField(max_length=10)
    ran_at = models.DateTimeField(auto_now_add=True)
    items_targeted = models.IntegerField(default=0)
    items_found = models.IntegerField(default=0)
    duration_sec = models.IntegerField(default=0)
    status = models.CharField(max_length=10, default="success")
    targeted_assets = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"{self.config} @ {self.ran_at}"