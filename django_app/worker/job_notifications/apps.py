# job_notifications/apps.py
from django.apps import AppConfig

class JobNotificationsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'job_notifications'
    
    def ready(self):
        import job_notifications.signals