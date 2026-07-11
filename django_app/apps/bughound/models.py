from django.db import models


class BughoundLog(models.Model):
    STATUS_CHOICES = [
        ('running', 'Running'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('stopped', 'Stopped'),
        ('queued', 'Queued'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running')
    log_output = models.TextField(blank=True, default='')
    celery_task_id = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"BugHound fetch — {self.status}"


class BughoundChange(models.Model):
    platform = models.CharField(max_length=20)
    program_name = models.CharField(max_length=255)
    change_type = models.CharField(max_length=20)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['-created_at']),
            models.Index(fields=['platform']),
        ]

    def __str__(self):
        return f"[{self.platform}] {self.program_name} — {self.change_type}"
