from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
import json


from django_app.apps.webhook.models import HookHit
from django_app.apps.utils.logger import get_logger
from django_app.apps.utils.notification import send_to_discord

logger = get_logger(__name__)


@csrf_exempt
def create_hook_hit(request):
    if not request.user.is_authenticated:
        requestMethod = request.method
        requestIp = request.headers.get("X-Real-Ip")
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
            rawHTTPRequest = rawHTTPRequest
        )
        new_hook_hit.save()
        send_to_discord(message=f"New Webhook Hit from `{requestIp}`", key="webhook_discord_webhook_url")
        logger.debug("New webhook hit saved.")
    
    return JsonResponse({"code": 200, "message": f"ok"})