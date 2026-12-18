import secrets

from django.conf import settings
from django.db import models


class CallbackToken(models.Model):
    token = models.CharField(max_length=64, unique=True)
    label = models.CharField(max_length=100, blank=True, default="")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_hit_at = models.DateTimeField(null=True, blank=True)

    @classmethod
    def generate(cls, user=None, label=""):
        token = secrets.token_hex(8)
        while cls.objects.filter(token=token).exists():
            token = secrets.token_hex(8)
        return cls.objects.create(token=token, label=label, user=user)

    def __str__(self):
        return self.label or self.token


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
    callback_token = models.ForeignKey(
        CallbackToken, on_delete=models.SET_NULL, null=True, blank=True
    )