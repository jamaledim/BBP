from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import redirect
from django_hosts.resolvers import reverse
from django_app.apps.utils.notification import send_to_discord
from django_app.apps.bxss.models import Report
from django_app.apps.utils.logger import get_logger
from django_app.core.settings import BASE_DIR, PROJECT_ROOT
import os
from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")
DOMAIN = os.getenv("DOMAIN")

logger = get_logger(__name__)

def index_view(request):
    """
        serves report.js if user is not authenticated
        serves bxss inboxs for authenticated user
    """
    if request.user.is_authenticated:
        return redirect(reverse('dashboard:inbox', host="root"))
    
    js_file_path = os.path.join(BASE_DIR, 'apps', 'bxss', 'static', 'bxss', 'report.js')
    js_content = open(js_file_path).read()
    js_content = js_content.replace("DOMAIN",f"//bx.{DOMAIN}/report")
    
    response_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Method": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, X-Requested-With",
        "Access-Control-Max-Age": "86400",
        "Content-Security-Policy": "default-src 'none'; script-src 'none'"
    }
    return HttpResponse(js_content, content_type='application/javascript', headers=response_headers)

@csrf_exempt
def post_report(request):
    """
        Saves report if request method is post
        serves report.js for other requests
    """
    print("post_report view called")
    response_headers = {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Method": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, X-Requested-With",
        "Access-Control-Max-Age": "86400"
    }
    
    if request.method == "POST":
        
        origin = request.POST.get("origin")
        useragent = request.POST.get("userAgent") or ""
        targetUrl = request.POST.get("targetUrl") or ""
        referer = request.POST.get("referer") or ""
        cookies = request.POST.get("cookies") or ""
        sessionStorage = request.POST.get("sessionStorage") or ""
        localStorage = request.POST.get("localStorage") or ""
        screenshot = request.POST.get("screenshot") or ""
        domContent = request.POST.get("domContent") or ""
        requesterIp = request.META.get("REMOTE_ADDR") or ""
        xForwardedFor = request.META.get('HTTP_X_FORWARDED_FOR') or ""
        browserTimeUnix = request.POST.get('browserTime') or ""
        if not origin:
            return HttpResponse("OK:)")
        try:
            new_report = Report(
                origin=origin, useragent=useragent, targetUrl=targetUrl, referer=referer,
                cookies=cookies, sessionStorage=sessionStorage, localStorage=localStorage,
                screenshot=screenshot, domContent=domContent, requesterIp=requesterIp, 
                xForwardedFor=xForwardedFor, browserTime=browserTimeUnix
            )
            new_report.save()
            send_to_discord(message=f"New Bxss Hit at `{origin}`", key="bxss_discord_webhook_url")
        except Exception as e:
            logger.exception(f"Failed to save bxss report: {e}")
            return HttpResponse("O.K")
        logger.debug(f"New bxss report saved.")
        return HttpResponse("OK, Logged!", headers=response_headers)
    logger.debug(f"Request with method {request.method} not allowed.")
    
    return redirect(reverse('catch_all', host="bxss"))
