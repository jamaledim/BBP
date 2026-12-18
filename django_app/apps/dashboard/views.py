from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy

from django_app.apps.bxss.models import Report
from django_app.apps.webhook.models import HookHit

from django_app.apps.utils.logger import get_logger

logger = get_logger(__name__)


def root_view(request):
    if request.user.is_authenticated:
        logger.debug(
            f"Dashboard accessed via user {request.user} via ip {request.META.get('REMOTE_ADDR')}"
        )
        return redirect(reverse_lazy("dashboard:dashboard"))

    else:
        return render(request, "dashboard/root.html")


# Dashboard Home
@login_required(login_url=reverse_lazy("dashboard:root"))
def dashboard_home(request):
    unread_reports = [r for r in Report.objects.all() if not r.is_read]
    hook_hits = [h for h in HookHit.objects.all() if not h.is_read]

    from bbpanel_watch.database.selectors import get_all_programs
    from django_app.apps.controlpanel.models import ScanJob
    active_programs = get_all_programs(count=True)
    completed_jobs = ScanJob.objects.filter(status="success").count()
    queued_jobs = ScanJob.objects.filter(status="queued").count()
    failed_jobs = ScanJob.objects.filter(status="failed").count()
    running_jobs = ScanJob.objects.filter(status="running").count()

    bh_completed = 0
    bh_failed = 0
    bh_queued = 0
    bh_running = 0
    recent_bh_changes = 0
    try:
        from django_app.apps.bughound.models import BughoundLog, BughoundChange
        bh_completed = BughoundLog.objects.filter(status="success").count()
        bh_failed = BughoundLog.objects.filter(status="failed").count()
        bh_queued = BughoundLog.objects.filter(status="queued").count()
        bh_running = BughoundLog.objects.filter(status="running").count()
        recent_bh_changes = BughoundChange.objects.count()
    except Exception:
        pass

    context = {
        "unread_reports_count": len(unread_reports),
        "hook_hits_count": len(hook_hits),
        "active_programs": active_programs,
        "completed_jobs": completed_jobs + bh_completed,
        "queued_jobs": queued_jobs + bh_queued,
        "failed_jobs": failed_jobs + bh_failed,
        "running_jobs": running_jobs + bh_running,
        "recent_events": recent_bh_changes + len(unread_reports) + len(hook_hits),
    }
    return render(request, "dashboard/home.html", context=context)


# webhook views
from django_app.apps.webhook.models import CallbackToken, HookHit
from django_app.apps.webhook.utils.hit_log_services import get_log_by_id
import json
import urllib.request


@login_required(login_url=reverse_lazy("dashboard:root"))
def logs_view(request):
    import os
    hook_hit_logs = HookHit.objects.all().order_by("-timestamp")
    callback_tokens = CallbackToken.objects.filter(user=request.user).order_by("-created_at")
    context = {
        "total_logs_count": len(hook_hit_logs),
        "unread_logs": [log for log in hook_hit_logs if not log.is_read],
        "read_logs": [log for log in hook_hit_logs if log.is_read],
        "callback_tokens": callback_tokens,
        "domain": os.getenv("DOMAIN", "localhost"),
    }
    return render(request, "webhook/inbox.html", context=context)


@login_required(login_url=reverse_lazy("dashboard:root"))
def generate_token_view(request):
    from django.http import JsonResponse
    if request.method != "POST":
        return JsonResponse({"message": "POST required"}, status=405)
    label = ""
    try:
        body = json.loads(request.body)
        label = (body.get("label") or "")[:100]
    except Exception:
        pass
    token_obj = CallbackToken.generate(user=request.user, label=label)
    logger.info(f"Callback token generated for user {request.user}")
    return JsonResponse({"token": token_obj.token, "label": token_obj.label})


@login_required(login_url=reverse_lazy("dashboard:root"))
def revoke_token_view(request, token_id):
    from django.http import JsonResponse
    if request.method != "POST":
        return JsonResponse({"message": "POST required"}, status=405)
    updated = CallbackToken.objects.filter(id=token_id, user=request.user).update(is_active=False)
    if not updated:
        return JsonResponse({"message": "Token not found"}, status=404)
    logger.info(f"Callback token {token_id} revoked by user {request.user}")
    return JsonResponse({"message": "revoked"})


@login_required(login_url=reverse_lazy("dashboard:root"))
def delete_token_view(request, token_id):
    from django.http import JsonResponse
    if request.method != "POST":
        return JsonResponse({"message": "POST required"}, status=405)
    token_obj = CallbackToken.objects.filter(id=token_id, user=request.user).first()
    if not token_obj:
        return JsonResponse({"message": "Token not found"}, status=404)
    token_obj.delete()
    logger.info(f"Callback token {token_id} deleted by user {request.user}")
    return JsonResponse({"message": "deleted"})


@login_required(login_url=reverse_lazy("dashboard:root"))
def log_details_view(request, log_id):
    log = get_log_by_id(log_id)
    context = {
        "log": log,
        "formatted_querryStrings": (
            json.dumps(json.loads(log.queryString), indent=2)
            if log.queryString
            else None
        ),
        "formatted_cookies": (
            json.dumps(json.loads(log.cookies), indent=2) if log.cookies else None
        ),
        "formatted_body": (
            json.dumps(json.loads(log.requestBody), indent=2)
            if log.requestBody
            else None
        ),
    }
    log.is_read = True
    log.save()
    logger.debug(f"Hook hit record with id {log_id} is now read.")
    return render(request, "webhook/loginfo.html", context=context)


@login_required(login_url=reverse_lazy("dashboard:root"))
def ip_lookup_view(request, ip):
    from django.http import JsonResponse
    try:
        url = f"http://ip-api.com/json/{ip}?fields=status,message,country,countryCode,region,regionName,city,isp,org,as,query"
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        return JsonResponse(data)
    except Exception:
        return JsonResponse({"status": "fail", "message": "Lookup failed"}, status=502)


# BXSS Views
from django.forms.models import model_to_dict
from django.http import JsonResponse, HttpResponseNotFound
import html, json
from datetime import datetime

from django_app.apps.bxss.utils.report_services import get_report_by_id
from django_app.apps.utils.format_cookies import parse_cookies
from django_app.apps.utils.fromatdatetime import format_unix_timestamp, is_24_past


@login_required(login_url=reverse_lazy("dashboard:root"))
def inbox_view(request):
    import os
    reports = Report.objects.all().order_by("-timestamp")
    unread_reports = [r for r in reports if not r.is_read]
    read_reports = [r for r in reports if r.is_read]
    bxss_host = f"bx.{os.getenv('DOMAIN', 'localhost')}"
    context = {
        "unread_reports": unread_reports,
        "read_reports": read_reports,
        "total_reports_count": len(reports),
        "bxss_host": bxss_host,
    }
    return render(request, "bxss/inbox.html", context=context)


@login_required(login_url=reverse_lazy("dashboard:root"))
def report_info_view(request, report_id):
    report = get_report_by_id(report_id)
    if not report:
        logger.debug(f"Report with id {report_id} not found.")
        return HttpResponseNotFound("<h1>404 Not Found!</h1>")
    formatted_localStorage = json.dumps(json.loads(report.localStorage), indent=2)
    formatted_sessionStorage = json.dumps(json.loads(report.sessionStorage), indent=2)
    cookies_dict = parse_cookies(report.cookies)
    formatted_cookies = json.dumps(cookies_dict, indent=2)
    context = {
        "report": model_to_dict(report),
        "browsertime": format_unix_timestamp(report.browserTime),
        "browsertime_iso": datetime.fromtimestamp(int(report.browserTime) / 1000).isoformat() if report.browserTime else "",
        "encodedDom": html.escape(report.domContent),
        "formatted_localStorage": formatted_localStorage,
        "formatted_sessionStorage": formatted_sessionStorage,
        "formatted_cookies": formatted_cookies,
        "timestamp": datetime.fromisoformat(str(report.timestamp)).strftime(
            "%B %d, %Y at %I:%M %p UTC"
        ),
        "timestamp_iso": str(report.timestamp),
    }
    report.is_read = True
    report.save()
    logger.debug(f"Report {report_id} is now read.")
    return render(request, "bxss/reportinfo.html", context=context)


from django_app.apps.utils.http_client import HTTPClient
from django.http import HttpResponseServerError
from django.views.decorators.csrf import csrf_exempt
from django_app.apps.utils.fromatdatetime import get_year_month
from django.views.decorators.cache import cache_page
from django.utils.html import escape
from urllib.parse import unquote
from django.utils.decorators import method_decorator

from django_app.apps.dashboard.pages.models.services import BaseServiceView

from bbpanel_watch.database.models.program import Programs
from bbpanel_watch.database.selectors.programs import (
    get_all_programs,
    get_program_by_name,
    delete_prg,
)
from bbpanel_watch.database.services.programs import upsert_program

api_base_url = "http://watch-fastapi:8001/api/"

"""
    index - watch_index in urls.py
    GET /watch/
    returns all programs by requesting /api/programs/all
"""


@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_index_view(request):
    programs = get_all_programs()

    response = {}
    if programs:
        response = {program.program_name: program.json() for program in programs}
        for _, details in response.items():
            details["formatted_date"] = get_year_month(details.get("created_date"))

    return render(request, "watch/index.html", context={"programs": response})


@csrf_exempt
@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_create_program(request):
    if request.method == "PUT":
        try:
            json_payload = json.loads(request.body)
            program_exists = get_program_by_name(
                program_name=json_payload["program_name"].lower()
            )

            if program_exists:
                return JsonResponse(
                    {
                        "message": f"{json_payload["program_name"].title()} already exists."
                    },
                    status=400,
                )
            else:
                result = upsert_program(
                    program_name=json_payload["program_name"].lower(),
                    scopes=json_payload["scopes"],
                    ooscopes=json_payload["ooscopes"],
                    config={},
                    url=json_payload["url"],
                )
                if not result:
                    return JsonResponse(
                        {
                            "message": f"something went wrong while creating {json_payload["program_name"].title()}"
                        },
                        status=500,
                    )
                return JsonResponse(
                    {
                        "message": f"{json_payload["program_name"].title()} created successfully"
                    }
                )
        except json.JSONDecodeError:
            return JsonResponse({"message": "Invalid JSON!"}, status=400)
    else:
        return render(request, "watch/create.html")


from bbpanel_watch.database.selectors.subdomains import get_subdomains
from bbpanel_watch.database.selectors.lives import get_lives
from bbpanel_watch.database.selectors.http import get_http_services


@cache_page(60 * 5)
@csrf_exempt
@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_program_view(request, program_name):

    # program details view - GET /api/programs/{program_name}
    if request.method == "GET":
        program = get_program_by_name(program_name.lower())

        if not program:
            return HttpResponseNotFound(f"{escape(program_name)} not found!")

        response = program.json()
        response["subdomains"] = [ sub.json() for sub in get_subdomains(program=program_name, limit=10) ]

        response["live_subdomains"] = [ sub.json() for sub in get_lives(program=program_name, limit=10) ]

        response["http_services"] = [ service.json() for service in get_http_services(program=program_name, limit=10) ]
        return render(
            request, "watch/program_details.html", context={"program": response}
        )

    # Delete program view - DELETE /api/programs/{program_name}
    elif request.method == "DELETE":
        result = delete_prg(program_name=program_name.lower())
        if result == 0:
            return JsonResponse(
                {"message": f"Couldn't delete {program_name.capitalize()}!"}, status=400
            )

        else:
            return JsonResponse(
                {"message": f"{program_name.capitalize()} Deleted successfully!"}
            )

    # Edit program view - PATCH /api/programs/{program_name}
    elif request.method == "PATCH":
        try:
            json_payload = json.loads(request.body)
            program = get_program_by_name(program_name=program_name.lower())

            if program:
                result = upsert_program(
                    program_name=program_name,
                    scopes=json_payload.get("scopes", program.scopes),
                    ooscopes=json_payload.get("ooscopes", program.ooscopes),
                    config={**dict(program.config), **json_payload.get("config", {})},
                    url=program.url,
                )
                if not result:
                    return JsonResponse(
                        {
                            "message": f"something went wrong while creating {json_payload["program_name"].title()}"
                        },
                        status=500,
                    )
                return JsonResponse(
                    {"message": f"{program_name} Updated successfully!"}
                )
            else:
                return JsonResponse(
                    {"message": f"Couldn't update {program_name}!"}, status=500
                )
        except json.JSONDecodeError:
            return JsonResponse({"message": f"Invalid JSON!"}, status=400)

    # get program overview - GET /api/{programs/program_name
    else:
        return render(
            request, "watch/program_details.html", context={"program": program}
        )


from django_app.apps.controlpanel.tasks.subdomains import VALID_PROVIDERS


@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_edit_program_view(request, program_name):
    program = get_program_by_name(program_name=program_name.lower())

    if not program:
        return HttpResponseNotFound(f"{escape(program_name)} not found!")
    response = program.json()
    return render(
        request,
        "watch/edit.html",
        context={"program": response, "valid_providers": VALID_PROVIDERS},
    )


@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_scope_stats(request, scope):
    program_name = request.GET.dict().get("program_name")

    if not program_name:
        return JsonResponse({"message": "program_name is required"}, status=400)

    scope_stats = {
        "subdomainCount": get_subdomains(
            program=program_name.lower(), scope=scope, count=True
        ),
        "liveCount": get_lives(program=program_name.lower(), scope=scope, count=True),
        "httpCount": get_http_services(
            program=program_name.lower(), scope=scope, count=True
        ),
    }

    return JsonResponse(scope_stats)


# fetch number of sumdomains, live subdomains and http services of a program based on provider
@login_required(login_url=reverse_lazy("dashboard:root"))
def watch_provider_stats(request, provider_name):
    program_name = request.GET.dict().get("program_name")

    if not program_name:
        return JsonResponse({"message": "program_name is required"}, status=400)

    provider_stats = {
        "subdomainCount": get_subdomains(
            program=program_name.lower(), provider=provider_name.lower(), count=True
        ),
        "liveCount": get_lives(
            program=program_name.lower(), provider=provider_name.lower(), count=True
        ),
        "httpCount": get_http_services(
            program=program_name.lower(), provider=provider_name.lower(), count=True
        ),
    }

    return JsonResponse(provider_stats)
