from django.db import models

# Create your models here.
class Report(models.Model):
    origin = models.CharField(max_length=255)
    useragent = models.CharField(max_length=255, blank=True, null=True)
    targetUrl = models.TextField(blank=True, null=True)
    referer = models.TextField(blank=True, null=True)
    cookies = models.TextField(blank=True, null=True)
    sessionStorage = models.TextField(blank=True, null=True)
    localStorage = models.TextField(blank=True, null=True)
    domContent = models.TextField(blank=True, null=True)
    screenshot = models.TextField(blank=True, null=True)
    xForwardedFor = models.CharField(max_length=255, blank=True, null=True)
    requesterIp = models.CharField(max_length=255, blank=True, null=True)
    browserTime = models.CharField(max_length=255, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)
    class Meta:
        app_label = 'bxss'