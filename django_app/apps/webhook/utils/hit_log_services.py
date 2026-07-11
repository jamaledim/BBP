def get_log_by_id(log_id):
    from django_app.apps.webhook.models import HookHit
    try:
        report = HookHit.objects.get(id=log_id)
        return report
    except Exception:
        return None