from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse, HttpResponseNotFound
from django.utils.timezone import now
import json


from django_app.apps.webhook.models import HookHit, CallbackToken
from django_app.apps.utils.logger import get_logger
from django_app.apps.utils.notification import send_to_discord

logger = get_logger(__name__)


def _get_active_callback_token(request):
    host = request.get_host()
    if ":" in host:
        host = host.rsplit(":", 1)[0]
    if ".hook." not in host:
        return None
    labels = [label for label in host.split(".hook.")[0].split(".") if label]
    if not labels:
        return None
    return CallbackToken.objects.filter(token__in=labels, is_active=True).first()


@csrf_exempt
def create_hook_hit(request):
    if not request.user.is_authenticated:
        token_obj = _get_active_callback_token(request)
        if token_obj is None:
            return HttpResponseNotFound()

        requestMethod = request.method
        requestIp = request.headers.get("X-Real-Ip") or request.META.get("REMOTE_ADDR", "")
        requestedUrl = request.build_absolute_uri()
        cookies = json.dumps(request.COOKIES)
        requestBody = request.body.decode('utf-8', errors='replace')
        queryString = json.dumps(request.GET.dict())
        userAgent = request.META.get("HTTP_USER_AGENT")
        referer = request.META.get("HTTP_REFERER")
        rawHTTPRequest = f"{requestMethod} {request.get_full_path()}\t\n"
        for header, value in request.headers.items():
            rawHTTPRequest += f"{header}: {value}\n"
        rawHTTPRequest += "\n" + requestBody

        new_hook_hit = HookHit(
            requestMethod = requestMethod,
            requestIp = requestIp,
            requestedUrl = requestedUrl,
            cookies = cookies,
            requestBody = requestBody,
            queryString = queryString,
            userAgent = userAgent,
            referer = referer,
            rawHTTPRequest = rawHTTPRequest,
            callback_token = token_obj
        )
        new_hook_hit.save()

        CallbackToken.objects.filter(id=token_obj.id).update(last_hit_at=now())
        send_to_discord(
            message=f"New Webhook Hit from `{requestIp}` on token `{token_obj}`",
            key="webhook_discord_webhook_url"
        )
        logger.debug("New webhook hit saved.")

    return JsonResponse({"code": 200, "message": f"ok"})
