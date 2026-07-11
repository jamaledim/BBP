from django.db import models

# Create your models here.
class HookHit(models.Model):
    requestIp = models.CharField(max_length=255)
    requestMethod = models.CharField(max_length=255)
    requestedUrl = models.URLField()
    cookies = models.TextField(null=True, blank=True)
    requestBody = models.TextField(null=True, blank=True)
    queryString = models.TextField(null=True, blank=True)
    userAgent = models.CharField(max_length=255)
    referer = models.CharField(max_length=255, null=True, blank=True)
    rawHTTPRequest = models.TextField()
    is_read = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)