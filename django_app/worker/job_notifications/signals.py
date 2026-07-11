# job_notifications/signals.py - Connect Celery events to WebSocket
from django.dispatch import receiver
from celery.signals import task_success, task_failure
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import json
from datetime import datetime

@receiver(task_success)
def handle_task_success(sender=None, **kwargs):
    task = kwargs.get('sender')
    result = kwargs.get('result')
    job_id = task.request.id
    user_id = task.request.kwargs.get('user_id')
    
    if not user_id:
        return
    
    channel_layer = get_channel_layer()
    
    # Prepare the payload
    payload = {
        "job_id": job_id,
        "status": "completed",
        "timestamp": datetime.now().isoformat(),
        "message": "Your job has completed successfully."
    }
    
    # Send to the user's channel group
    async_to_sync(channel_layer.group_send)(
        f"user_{user_id}",
        {
            "type": "job.status",
            "message": payload
        }
    )

@receiver(task_failure)
def handle_task_failure(sender=None, **kwargs):
    task = kwargs.get('sender')
    exception = kwargs.get('exception')
    job_id = task.request.id
    user_id = task.request.kwargs.get('user_id')
    
    if not user_id:
        return
    
    channel_layer = get_channel_layer()
    
    # Prepare the payload
    payload = {
        "job_id": job_id,
        "status": "failed",
        "timestamp": datetime.now().isoformat(),
        "message": f"Your job has failed: {str(exception)}"
    }
    
    # Send to the user's channel group
    async_to_sync(channel_layer.group_send)(
        f"user_{user_id}",
        {
            "type": "job.status",
            "message": payload
        }
    )