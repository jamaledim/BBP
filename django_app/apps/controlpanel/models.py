from django.db import models
from django.core.exceptions import ValidationError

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
            "finished_at": self.finished_at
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
    value = models.CharField(max_length=500)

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