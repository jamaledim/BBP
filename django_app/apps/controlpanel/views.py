from django.shortcuts import render
from django.views import View
from django.http import JsonResponse, HttpResponse, HttpResponseNotFound, HttpResponseBadRequest
from django.urls import reverse, reverse_lazy
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.core.exceptions import ValidationError
from django.utils.timezone import make_aware, now

from django_app.apps.controlpanel.models import ScanJob, GlobalSetting
from django_app.apps.utils.fromatdatetime import format_relative_datetime
from django_app.apps.utils.system_utils import get_system_utilization
from django_app.apps.controlpanel.tasks.subdomains import VALID_PROVIDERS
from django_app.apps.controlpanel.tasks.config import config
from django_app.apps.controlpanel.tasks.broker import queue_job


from datetime import datetime
import json
import os
from urllib.parse import urlparse

# validators
from django_app.apps.utils.validators import validate_program_config

# services
from bbpanel_watch.database.services import upsert_program

# selectors

from bbpanel_watch.database.selectors import (
    get_unsynced_programs,
    get_all_programs,
    get_program_by_id,
    get_subdomains,
    get_lives,
    get_http_services,
)
from django_app.apps.controlpanel.tasks.selectors import (
    get_all_jobs,
    get_jobs,
    get_job_by_id,
    get_next_queued_job,
    get_last_completed_job,
)


# Create your views here.


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class CPIndex(View):
    def get(self, request):
        program_count = get_all_programs(count=True)
        total_jobs = get_all_jobs(count=True)
        active_jobs = get_jobs(status="running", count=True)
        queued_jobs = get_jobs(status="queued", count=True)
        last_completed_job_time = get_last_completed_job(time=True)
        next_scan = get_next_queued_job()
        
        next_scan_time = (
            format_relative_datetime(next_scan.scheduled_time)
            if next_scan
            else "No Entry"
        )
        next_scan_iso = next_scan.scheduled_time.isoformat() if next_scan else None
        last_scan_time = (
            format_relative_datetime(last_completed_job_time)
            if last_completed_job_time
            else "No Entry"
        )
        last_scan_iso = last_completed_job_time.isoformat() if last_completed_job_time else None
        next_scan_type = next_scan.scan_type if next_scan else "No Entry"
        programs = {
            program["program_name"]: program.json()
            for program in get_unsynced_programs(new=False)
        }
        for _, details in programs.items():
            url = urlparse(details.get("url").get("submit_url"))
            details["shortend_url"] = f"{url.hostname}/{url.path.split('/')[1]}"
            details["scan"] = {}
            program_last_scan_time = get_last_completed_job(
                program_id=details["program_id"], 
                time=True
            )
            program_next_scan_time = get_next_queued_job(
                program_id=details["program_id"], time=True
            )
            details["scan"]["last_scan"] = (
                format_relative_datetime(program_last_scan_time)
                if program_last_scan_time
                else None
            )
            details["scan"]["last_scan_iso"] = (
                program_last_scan_time.isoformat()
                if program_last_scan_time
                else None
            )
            details["scan"]["next_scheduled"] = (
                format_relative_datetime(program_next_scan_time)
                if program_next_scan_time
                else None
            )
            details["scan"]["next_scheduled_iso"] = (
                program_next_scan_time.isoformat()
                if program_next_scan_time
                else None
            )
        system_utils = get_system_utilization()

        context = {
            "program_count": program_count,
            "active_jobs": active_jobs if active_jobs else 0,
            "queued_jobs": queued_jobs if queued_jobs else 0,
            "total_jobs": total_jobs if total_jobs else 0,
            "next_scan_time": next_scan_time,
            "next_scan_iso": next_scan_iso,
            "last_scan_time": last_scan_time,
            "last_scan_iso": last_scan_iso,
            "next_scan_type": next_scan_type,
            "system_utils": system_utils,
            "programs": programs,
        }
        if request.GET.dict().get("update"):
            return JsonResponse({"data": context})
        return render(request, "controlpanel/index.html", context=context)


VALID_SCAN_TYPES = ["subdomain_enum", "subdomain_live", "http_service"]
DEFAULT_PROGRAM_CONFIG = config()


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ConfigureScan(View):
    def post(self, request, program_id):
        try:
            json_payload = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"message": "Invalid JSON."}, status=400)
        except Exception as e:
            return JsonResponse({"message": f"Something went wrong! - {e}"}, status=500)

        program_obj = get_program_by_id(program_id=program_id)
        if not program_obj:
            JsonResponse({"message": "Program not found!"}, status=404)
            
        program = program_obj.json()
        program_name = program["program_name"]
        scopes = program["scopes"]
        ooscopes = program["ooscopes"]
        url = program["url"]

       
        
        subdomain_scan_config = json_payload.get("subdomain", {})
        ns_scan_config = json_payload.get("lives", {})
        http_scan_config = json_payload.get("http", {})
        config = {  
            "program_id": json_payload.get("program_id", None),
            "scopes": json_payload.get("scopes", None),
            "subdomain": subdomain_scan_config,
            "lives": ns_scan_config,
            "http": http_scan_config
        }

        try:
            validated_config = validate_program_config(config)
        except ValidationError as e:
            return JsonResponse({"message": e.message}, status=400)
        result = upsert_program(
            program_name=program_name,
            scopes=scopes,
            ooscopes=ooscopes,
            config=validated_config,
            url=url
        )
        
        if not result:
            return JsonResponse({"message": f"Something went wrong while saving {program_name.title()}."}, status=500)
        
        return JsonResponse({"message": f"Configured scan for {program_name.title()} successfully"})

    def get(self, request, program_id):
        
        if not program_id:
            return HttpResponseBadRequest("program id is required".title())

        program_obj = get_program_by_id(program_id=program_id)

        if not program_obj:
            return HttpResponseNotFound("program not found".title())

        program = program_obj.json()
        threads_config = {
            "live": {
                "currentVal": 100,
                "minVal": 100,
                "maxVal": 5000,
                "decimalPoints": 0,
                "incrementAmount": 50,
            },
            "http": {
                "currentVal": 10,
                "minVal": 1,
                "maxVal": 500,
                "decimalPoints": 0,
                "incrementAmount": 1,
            },
        }
        
        context = {
            "program": program,
            "providers": VALID_PROVIDERS,
            "threads_config": threads_config,
            "resolvers": config().get("name_resolution").get("resolvers")
        }
        
        if not program["config"]:
            return render(request, "controlpanel/createscanconfig.html", context=context)
        else:
            context["existing_config"] = program["config"]
            return render(request, "controlpanel/editscanconfig.html", context=context)

@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ProgramsActions(View):

    def post(self, request):

        try:
            json_payload = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"message": "Invalid JSON"}, status=400)
        except Exception as e:
            return JsonResponse({"message": f"Something went wrong!\n{e}"}, status=500)

        action_type = json_payload.get("action")
        if action_type in ["sync", "refresh"]:
            unsynced_programs = get_unsynced_programs(new=True)

            if not unsynced_programs:
                return JsonResponse({"message": "All programs are already synced!"})
            for program in unsynced_programs:
                program.isNew = False
                program.save()
            return JsonResponse(
                {
                    "message": f"{len(unsynced_programs)} unsynced programs have been synced."
                }
            )
        else:
            return JsonResponse({"message": f"{action_type} not supported."})

@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ScanTrigger(View):
    
    def post(self, request):
        try:
            json_data = json.loads(request.body)
            
            program_id = json_data.get("program_id")
            program = get_program_by_id(program_id=program_id)
            
            if not program:
                return JsonResponse({"message": "program not found."}, status=404)
            
            has_active = get_jobs(program_id=program_id, status="running", count=True)

            max_active = int(GlobalSetting.get("max_active_jobs", 1))
            active_total = get_jobs(status="running", count=True)

            scan_types = json_data.get("scan_types")
            scan_types_sorted = sorted(scan_types, reverse=True)
            scan_parameters = json_data.get("scan_parameters", {})
            triggered_by = ""
            first_dispatched = False
            
            scheduled_time_ms = json_data.get("scheduled_time")
            if scheduled_time_ms in [0, "now", None]:
                scheduled_time = make_aware(datetime.now())
                triggered_by = "manual"
            else:
                scheduled_time = make_aware(datetime.fromtimestamp(scheduled_time_ms / 1000))
                triggered_by = "auto"

            VALID_SCAN_TYPES = ["subdomain", "lives", "http"]
            queued_count = 0
            started_count = 0
            for scan_type in scan_types_sorted:
                if scan_type not in VALID_SCAN_TYPES:
                    return JsonResponse({"message": f"Invalid scan type - {scan_type}"}, status=400)

                job = ScanJob.objects.create(
                    program_id=program_id,
                    scheduled_time=scheduled_time,
                    scan_type=scan_type,
                    scan_parameters=scan_parameters,
                    triggered_by=triggered_by
                )
                now_dt = make_aware(datetime.now())
                should_queue = (has_active or active_total >= max_active or first_dispatched) and scheduled_time <= now_dt
                if should_queue:
                    queued_count += 1
                elif scheduled_time <= now_dt:
                    queue_job(job=job, run_at=0)
                    started_count += 1
                    first_dispatched = True
                else:
                    queue_job(job=job, run_at=scheduled_time)
                    started_count += 1
                    first_dispatched = True

            name = program.program_name if hasattr(program, 'program_name') else program.json().get("program_name", "")
            if queued_count and started_count:
                return JsonResponse({"message": f"Scan started ({started_count}) and queued ({queued_count}) for {name}"})
            if queued_count:
                return JsonResponse({"message": f"Job queued — will start when resources are available for {name}"})
            return JsonResponse({"message": f"Scan started successfully for {name}"})
        except ValidationError as e:
            return JsonResponse({"message": e.message}, status=400)
        except Exception as e:
            return JsonResponse({"message": f"something went wrong {str(e)}"}, status=400)
 
@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)       
class JobsView(View):
    def get(self, request, program_id=None):
        if program_id:
            jobs_qs = get_jobs(program_id=program_id).order_by("-created_at")[:20]
        else:
            jobs_qs = get_all_jobs()

        jobs = [job.json() for job in jobs_qs]
        return JsonResponse(jobs, safe=False)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class JobStatusView(View):
    def get(self, request, program_id):
        active = get_jobs(program_id=program_id, status="running").first()
        queued = get_jobs(program_id=program_id, status="queued").first()
        last = get_last_completed_job(program_id=program_id)

        return JsonResponse({
            "active": active.json() if active else None,
            "queued": queued.json() if queued else None,
            "last": last.json() if last else None,
        })


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class SystemUtilsView(View):
    def get(self, request):
        return JsonResponse(get_system_utilization())


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class JobActionView(View):
    def post(self, request, scan_id):
        try:
            action = json.loads(request.body).get("action", "stop")
            job = get_job_by_id(scan_id=scan_id)
            if not job:
                return JsonResponse({"message": "Job not found."}, status=404)
            if action == "status":
                return JsonResponse({"job": job.json()})
            if action == "stop" and job.status == "running":
                job.status = "failed"
                job.finished_at = now()
                job.current_step = "stopped"
                job.save()
                from django_app.apps.controlpanel.tasks.notification import _process_next_queued_job
                _process_next_queued_job(job.program_id)
                return JsonResponse({"message": "Job stopped."})
            return JsonResponse({"message": f"Cannot {action} job with status {job.status}."}, status=400)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)

    def delete(self, request, scan_id):
        try:
            job = get_job_by_id(scan_id=scan_id)
            if not job:
                return JsonResponse({"message": "Job not found."}, status=404)
            if job.status == "queued":
                job.delete()
                return JsonResponse({"message": "Queued job removed."})
            return JsonResponse({"message": f"Cannot remove job with status {job.status}."}, status=400)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class GlobalSettingsView(View):
    def get(self, request):
        return JsonResponse({
            "max_active_jobs": int(GlobalSetting.get("max_active_jobs", 1)),
            "scan_discord_webhook_url": GlobalSetting.get("scan_discord_webhook_url") or "",
            "bxss_discord_webhook_url": GlobalSetting.get("bxss_discord_webhook_url") or "",
            "webhook_discord_webhook_url": GlobalSetting.get("webhook_discord_webhook_url") or "",
            "discord_notifications": GlobalSetting.get("discord_notifications", "true"),
            "github_tokens": GlobalSetting.get("github_tokens") or "",
            "chaos_token": GlobalSetting.get("chaos_token") or "",
            "subfinder_provider_config": GlobalSetting.get("subfinder_provider_config") or "",
        })

    def post(self, request):
        try:
            data = json.loads(request.body)

            val = data.get("max_active_jobs")
            if val is not None:
                val = int(val)
                if val < 1 or val > 50:
                    return JsonResponse({"message": "Max jobs must be between 1 and 50."}, status=400)
                GlobalSetting.set("max_active_jobs", val)

            for key in ["scan_discord_webhook_url", "bxss_discord_webhook_url", "webhook_discord_webhook_url", "github_tokens", "chaos_token"]:
                if key in data:
                    val = str(data[key]).strip()
                    GlobalSetting.set(key, val)

            if "subfinder_provider_config" in data:
                val = data["subfinder_provider_config"]
                if val:
                    try:
                        import yaml
                        yaml.safe_load(val)
                    except yaml.YAMLError:
                        return JsonResponse({"message": "Subfinder provider config is not valid YAML."}, status=400)
                GlobalSetting.set("subfinder_provider_config", val)

            if "discord_notifications" in data:
                GlobalSetting.set("discord_notifications", "true" if data["discord_notifications"] else "false")

            return JsonResponse({"message": "Settings saved."})
        except (ValueError, TypeError):
            return JsonResponse({"message": "Invalid value."}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ResultsView(View):
    def get(self, request, program_id):
        program = get_program_by_id(program_id=program_id)
        if not program:
            return HttpResponseNotFound("Program not found.")

        program_data = program.json()
        program_name = program_data.get("program_name")

        data_type = request.GET.get("type")
        if data_type == "subdomains":
            items = list(get_subdomains(program=program_name, limit=100, page=1))
            return JsonResponse({"subdomains": [s.subdomain for s in items]}, safe=False)
        if data_type == "lives":
            items = list(get_lives(program=program_name, limit=100, page=1))
            return JsonResponse({"lives": [{"subdomain": s.subdomain, "ips": s.ips, "providers": s.providers} for s in items]}, safe=False)
        if data_type == "http":
            items = list(get_http_services(program=program_name, limit=100, page=1))
            return JsonResponse({"http": [{"subdomain": s.subdomain, "title": s.title, "status_code": s.status_code, "tech": s.tech} for s in items]}, safe=False)

        subdomain_count = get_subdomains(program=program_name, count=True)
        live_count = get_lives(program=program_name, count=True)
        http_count = get_http_services(program=program_name, count=True)

        recent_lives = list(get_lives(program=program_name, limit=10, page=1, fresh=True))
        recent_http = list(get_http_services(program=program_name, limit=10, page=1))

        jobs = list(get_jobs(program_id=program_id).order_by("-created_at")[:20])
        completed_jobs = get_jobs(program_id=program_id, status="success").count()
        failed_jobs = get_jobs(program_id=program_id, status="failed").count()

        provider_counts = {}
        program_config = program_data.get("config", {}).get("subdomain", {}).get("passive_providers", [])
        for provider in program_config:
            provider_counts[provider] = get_subdomains(program=program_name, provider=provider, count=True)

        context = {
            "program": program_data,
            "subdomain_count": subdomain_count,
            "live_count": live_count,
            "http_count": http_count,
            "recent_lives": recent_lives,
            "recent_http": recent_http,
            "jobs": jobs,
            "completed_jobs": completed_jobs,
            "failed_jobs": failed_jobs,
            "provider_counts": provider_counts,
        }
        return render(request, "controlpanel/results.html", context=context)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class DataDetailView(View):
    PAGE_SIZE = 25

    def get(self, request, program_id, data_type):
        program = get_program_by_id(program_id=program_id)
        if not program:
            return HttpResponseNotFound("Program not found.")

        program_data = program.json()
        program_name = program_data.get("program_name")
        page = int(request.GET.get("page", 1))
        limit = self.PAGE_SIZE
        fresh = request.GET.get("fresh") == "1"
        target_subdomain = request.GET.get("subdomain") or ""
        search_query = request.GET.get("search") or ""
        status_filter = request.GET.get("status") or ""
        provider_filter = request.GET.get("provider") or ""
        order_by = request.GET.get("order") or ""
        if order_by not in ("created_date", "-created_date", "last_update", "-last_update"):
            order_by = None

        if data_type == "subdomains":
            count = get_subdomains(program=program_name, provider=provider_filter or None, search=search_query or None, fresh=fresh, count=True, order_by=order_by)
            items = list(get_subdomains(program=program_name, provider=provider_filter or None, search=search_query or None, fresh=fresh, limit=limit, page=page, order_by=order_by))
            headers = ["Subdomain", "Scope", "Providers", "Created", "Last Updated"]
            rows = [
                [s.subdomain, s.scope or "---", ", ".join(s.providers or []),
                 s.created_date.isoformat() if s.created_date else "",
                 s.last_update.isoformat() if s.last_update else ""]
                for s in items
            ]
            extra = "subdomains"
        elif data_type == "lives":
            count = get_lives(program=program_name, provider=provider_filter or None, fresh=fresh, subdomain=target_subdomain or None, search=search_query or None, count=True, order_by=order_by)
            items = list(get_lives(program=program_name, provider=provider_filter or None, fresh=fresh, subdomain=target_subdomain or None, search=search_query or None, limit=limit, page=page, order_by=order_by))
            headers = ["Subdomain", "IPs", "Providers", "Scope", "Created", "Last Updated"]
            rows = [
                [s.subdomain, ", ".join(s.ips or []),
                 ", ".join(s.providers or []), s.scope or "---",
                 s.created_at.isoformat() if hasattr(s, 'created_at') and s.created_at else
                 s.created_date.isoformat() if s.created_date else "",
                 s.last_update.isoformat() if s.last_update else ""]
                for s in items
            ]
            extra = "lives"
        elif data_type == "http":
            count = get_http_services(program=program_name, fresh=fresh, subdomain=target_subdomain or None, search=search_query or None, status=status_filter or None, count=True, order_by=order_by)
            items = list(get_http_services(program=program_name, fresh=fresh, subdomain=target_subdomain or None, search=search_query or None, status=status_filter or None, limit=limit, page=page, order_by=order_by))
            headers = ["Subdomain", "Title", "Status", "Tech", "URL", "Created", "Last Updated"]
            rows = [
                [s.subdomain, s.title or "—", s.status_code,
                 ", ".join(s.tech or []), s.url or "—",
                 s.created_date.isoformat() if s.created_date else "",
                 s.last_update.isoformat() if s.last_update else ""]
                for s in items
            ]
            extra = "http"
        else:
            return HttpResponseNotFound("Invalid data type.")

        total_pages = max(1, (count + limit - 1) // limit)

        available_providers = program_data.get("config", {}).get("subdomain", {}).get("passive_providers", [])

        context = {
            "program": program_data,
            "data_type": data_type,
            "headers": headers,
            "rows": rows,
            "count": count,
            "page": page,
            "total_pages": total_pages,
            "prev_page": page - 1 if page > 1 else None,
            "next_page": page + 1 if page < total_pages else None,
            "extra": extra,
            "target_subdomain": target_subdomain,
            "search_query": search_query,
            "status_filter": status_filter,
            "provider_filter": provider_filter,
            "available_providers": available_providers,
            "current_order": order_by or "",
        }
        return render(request, "controlpanel/data_detail.html", context=context)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class JobDetailView(View):
    def get(self, request, program_id):
        program = get_program_by_id(program_id=program_id)
        if not program:
            return HttpResponseNotFound("Program not found.")

        program_data = program.json()
        jobs = list(get_jobs(program_id=program_id).order_by("-created_at"))

        context = {
            "program": program_data,
            "jobs": jobs,
        }
        return render(request, "controlpanel/job_detail.html", context=context)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ApiDetailView(View):
    def get(self, request, data_type, subdomain):
        fields_param = request.GET.get("fields", "")
        fields = fields_param.split(",") if fields_param else None

        if data_type == "subdomain":
            from bbpanel_watch.database.selectors import get_single_subdomain
            item = get_single_subdomain(subdomain)
        elif data_type == "live":
            from bbpanel_watch.database.selectors import get_single_live
            item = get_single_live(subdomain)
        elif data_type == "http":
            from bbpanel_watch.database.selectors import get_single_http_service
            item = get_single_http_service(subdomain)
        else:
            return JsonResponse({"error": "Invalid type"}, status=400)

        if not item:
            return JsonResponse({"error": "Not found"}, status=404)

        data = item._data if hasattr(item, '_data') else item.to_mongo().to_dict()
        if fields:
            data = {k: str(v) for k, v in data.items() if k in fields}

        return JsonResponse(data, safe=False, json_dumps_params={"indent": 2})


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class BatchApiView(View):
    def get(self, request, data_type, program_id):
        program = get_program_by_id(program_id=program_id)
        if not program:
            return HttpResponseNotFound("Program not found.")

        program_name = program.json().get("program_name")
        fmt = request.GET.get("format", "json")
        fields_param = request.GET.get("fields", "")

        if data_type == "subdomains":
            items = list(get_subdomains(program=program_name, limit=5000, page=1))
        elif data_type == "lives":
            items = list(get_lives(program=program_name, limit=5000, page=1))
        elif data_type == "http":
            items = list(get_http_services(program=program_name, limit=5000, page=1))
        else:
            return JsonResponse({"error": "Invalid type"}, status=400)

        if fmt == "txt":
            text = "\n".join([s.subdomain for s in items])
            return HttpResponse(text, content_type="text/plain")

        fields = fields_param.split(",") if fields_param else []
        skip_fields = {"created_date", "last_update", "_id", "_cls"}
        data = []
        for s in items:
            raw = s._data if hasattr(s, '_data') else s.to_mongo().to_dict()
            entry = {"program_name": str(program_name), "subdomain": str(raw.get("subdomain", ""))}
            if fields:
                for f in fields:
                    fl = f.lower().replace(" ", "_")
                    if fl in raw and fl not in skip_fields:
                        entry[f] = str(raw[fl])
            else:
                for k, v in raw.items():
                    if k not in skip_fields:
                        entry[k] = str(v)
            data.append(entry)

        return JsonResponse(data, safe=False, json_dumps_params={"indent": 2})


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ApiDocsView(View):
    def get(self, request):
        endpoints = [
            {"method": "GET", "path": "/cp/api/subdomains/batch/{program_id}/", "desc": "All subdomains for a program", "params": "?fields=Scope,Providers&format=txt"},
            {"method": "GET", "path": "/cp/api/lives/batch/{program_id}/", "desc": "All live hosts for a program", "params": "?fields=IPs,Tag&format=txt"},
            {"method": "GET", "path": "/cp/api/http/batch/{program_id}/", "desc": "All HTTP services for a program", "params": "?fields=Title,Status,URL&format=txt"},
            {"method": "GET", "path": "/cp/api/{type}/{subdomain}/", "desc": "Single item details (type=subdomains|lives|http)"},
        ]
        return render(request, "controlpanel/api_docs.html", {"endpoints": endpoints})


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class ScanAllView(View):
    def post(self, request):
        try:
            body = json.loads(request.body)
            scan_type = body.get("scan_type", "subdomain")
            if scan_type == "subdomain":
                from django_app.apps.controlpanel.tasks.scan_all import scan_all_subdomains
                scan_all_subdomains.delay()
            elif scan_type == "lives":
                from django_app.apps.controlpanel.tasks.scan_all import scan_all_lives
                scan_all_lives.delay()
            elif scan_type == "http":
                from django_app.apps.controlpanel.tasks.scan_all import scan_all_http
                scan_all_http.delay()
            else:
                return JsonResponse({"message": "Invalid scan type."}, status=400)
            return JsonResponse({"message": f"Scan all ({scan_type}) started for all programs."})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class PeriodicScanView(View):
    def post(self, request):
        try:
            body = json.loads(request.body)
            program_id = body.get("program_id")
            scan_types = body.get("scan_types", [])
            interval_hours = int(body.get("interval_hours", 24))
            if not program_id or not scan_types:
                return JsonResponse({"message": "Program and scan types required."}, status=400)
            if interval_hours < 1:
                return JsonResponse({"message": "Interval must be at least 1 hour."}, status=400)

            from django_celery_beat.models import PeriodicTask, IntervalSchedule
            schedule, _ = IntervalSchedule.objects.get_or_create(every=interval_hours, period=IntervalSchedule.HOURS)

            name = f"periodic-{program_id}-{'-'.join(sorted(scan_types))}"
            PeriodicTask.objects.filter(name=name).delete()
            PeriodicTask.objects.create(
                interval=schedule,
                name=name,
                task="django_app.apps.controlpanel.tasks.broker.queue_periodic_scan",
                kwargs=json.dumps({"program_id": program_id, "scan_types": scan_types}),
            )
            from django_app.apps.controlpanel.tasks.broker import queue_periodic_scan
            queue_periodic_scan.delay(program_id=program_id, scan_types=scan_types)
            return JsonResponse({"message": f"Periodic scan set ({', '.join(scan_types)}) every {interval_hours}h. Starting now."})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)

    def delete(self, request):
        try:
            body = json.loads(request.body)
            program_id = body.get("program_id")
            from django_celery_beat.models import PeriodicTask
            PeriodicTask.objects.filter(name__startswith=f"periodic-{program_id}-").delete()
            return JsonResponse({"message": "Periodic scan removed."})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class GlobalTrackingView(View):
    PAGE_SIZE = 15

    def get(self, request):
        from django_app.apps.controlpanel.models import ScanJob
        from bbpanel_watch.database.selectors import get_all_programs, get_program_by_id as _get_pb

        fmt = request.GET.get("format")
        data_type = request.GET.get("type")
        page = int(request.GET.get("page", 1))

        if fmt == "json":
            if data_type == "scan":
                offset = (page - 1) * self.PAGE_SIZE
                jobs = ScanJob.objects.all().order_by("-created_at")[offset:offset + self.PAGE_SIZE]
                programs = {str(p.program_id): p for p in get_all_programs()}
                result = []
                for j in jobs:
                    p = programs.get(j.program_id) or _get_pb(program_id=j.program_id)
                    name = (getattr(p, 'name', None) or getattr(p, 'program_name', None)) if p else None
                    result.append({
                        "scan_id": str(j.scan_id), "program_id": j.program_id,
                        "program_display": name or j.program_id[:12],
                        "scan_type": j.scan_type, "status": j.status,
                        "current_step": j.current_step, "triggered_by": j.triggered_by,
                        "created_at": j.created_at,
                    })
                return JsonResponse(result, safe=False)
            elif data_type == "bh":
                try:
                    from django_app.apps.bughound.models import BughoundLog
                    offset = (page - 1) * 10
                    logs = BughoundLog.objects.all().order_by("-created_at")[offset:offset + 10]
                    result = []
                    for l in logs:
                        output = l.log_output or ""
                        if l.status == "queued": s = "Deferred — waiting for resources"
                        elif l.status == "running": s = "Fetch in progress..."
                        elif l.status == "failed":
                            lines = [x for x in output.split("\n") if "ERROR" in x or "Error" in x]
                            s = lines[0][:100] if lines else "Fetch failed"
                        else: s = "Fetch completed"
                        result.append({"id": l.id, "status": l.status, "job_summary": s, "created_at": l.created_at, "finished_at": l.finished_at})
                    return JsonResponse(result, safe=False)
                except Exception:
                    return JsonResponse([], safe=False)
            elif data_type == "wf":
                from django_app.apps.controlpanel.models import WatchFreshLog
                from bbpanel_watch.database.selectors import get_program_by_id as _get_pb
                offset = (page - 1) * self.PAGE_SIZE
                logs = WatchFreshLog.objects.all().order_by("-ran_at")[offset:offset + self.PAGE_SIZE]
                result = []
                for l in logs:
                    pid = l.config.program_id
                    prog = _get_pb(program_id=pid)
                    pname = (getattr(prog, 'name', None) or getattr(prog, 'program_name', None)) if prog else None
                    result.append({
                        "id": l.id, "mode": l.mode, "program_id": pid,
                        "job_type": l.config.job_type,
                        "program_display": pname or pid[:8],
                        "items_targeted": l.items_targeted, "items_found": l.items_found,
                        "duration_sec": l.duration_sec, "status": l.status,
                        "ran_at": l.ran_at.isoformat() if l.ran_at else None,
                        "targeted_assets": l.targeted_assets or [],
                    })
                return JsonResponse(result, safe=False)
            elif data_type == "counts":
                bh_count = 0
                try:
                    from django_app.apps.bughound.models import BughoundLog
                    bh_count = BughoundLog.objects.count()
                except Exception: pass
                wf_count = 0
                try:
                    from django_app.apps.controlpanel.models import WatchFreshLog
                    wf_count = WatchFreshLog.objects.count()
                except Exception: pass
                return JsonResponse({"scan": ScanJob.objects.count(), "bh": bh_count, "wf": wf_count})

        scan_jobs = list(ScanJob.objects.all().order_by("-created_at")[:50])
        programs = {str(p.program_id): p for p in get_all_programs()}
        for j in scan_jobs:
            p = programs.get(j.program_id) or _get_pb(program_id=j.program_id)
            if p:
                j.program_display = getattr(p, 'name', None) or getattr(p, 'program_name', j.program_id[:12])
            else:
                j.program_display = j.program_id[:12]

        bughound_logs = []
        try:
            from django_app.apps.bughound.models import BughoundLog
            for l in BughoundLog.objects.all().order_by("-created_at")[:20]:
                output = l.log_output or ""
                if l.status == "queued":
                    l.job_summary = "Deferred — waiting for resources"
                elif l.status == "running":
                    l.job_summary = "Fetch in progress..."
                elif l.status == "failed":
                    lines = [x for x in output.split("\n") if "ERROR" in x or "Error" in x or "Traceback" in x]
                    l.job_summary = lines[0][:100] if lines else "Fetch failed"
                else:
                    counts = ""
                    for coll in ["hackerone_program", "bugcrowd_program", "intigriti_program", "yeswehack_program"]:
                        try:
                            from mongoengine.connection import get_db
                            db = get_db()
                            if db and coll in db.list_collection_names():
                                c = db[coll].count_documents({})
                                if c > 0:
                                    name = coll.replace("_program", "").title()
                                    counts += f"{name}: {c}, "
                        except Exception:
                            pass
                    l.job_summary = f"Done — {counts.rstrip(', ')}" if counts else "Fetch completed"
                bughound_logs.append(l)
        except Exception:
            pass

        recurring_tasks = []
        try:
            from django_celery_beat.models import PeriodicTask
            from bbpanel_watch.database.selectors import get_program_by_id
            from datetime import timedelta
            raw_tasks = list(PeriodicTask.objects.filter(name__startswith="periodic-").order_by("-last_run_at")[:20])
            raw_tasks += list(PeriodicTask.objects.filter(name__contains="bughound").order_by("-last_run_at")[:5])
            raw_tasks += list(PeriodicTask.objects.filter(task__contains="watch_fresh").order_by("-last_run_at")[:5])
            for t in raw_tasks:
                next_run = None
                if t.last_run_at and t.interval:
                    try:
                        next_run = t.last_run_at + timedelta(**{t.interval.period: t.interval.every})
                    except Exception:
                        pass
                elif t.last_run_at and t.crontab:
                    try:
                        sched = t.crontab.schedule
                        next_run = sched.remaining_estimate(t.last_run_at) + t.last_run_at
                    except Exception:
                        pass
                display = {"name": t.name, "task": t.task, "interval": str(t.interval),
                           "last_run_at": t.last_run_at, "next_run_at": next_run, "enabled": t.enabled}
                if t.name.startswith("periodic-"):
                    parts = t.name.replace("periodic-", "").split("-")
                    pid = "-".join(parts[:5]) if len(parts) >= 5 else parts[0]
                    stypes = "-".join(parts[5:]) if len(parts) > 5 else ""
                    program = get_program_by_id(program_id=pid) if pid else None
                    pname = program.name if program and hasattr(program, 'name') else (program.program_name if program and hasattr(program, 'program_name') else pid[:8])
                    display["name"] = f"{pname} ({stypes})" if stypes else str(pname)
                    display["task"] = "Periodic Scan"
                elif "bughound" in t.name.lower():
                    display["name"] = "BugHound Fetch"
                    display["task"] = "Bulletin Board Sync"
                elif "watch" in t.name.lower() and "fresh" in t.name.lower():
                    display["name"] = "Watch Fresh Tick"
                    display["task"] = "Re-fresh Watch Jobs"
                display["raw_name"] = t.name
                recurring_tasks.append(display)
        except Exception:
            pass

        # Add WatchFreshConfig user-configured intervals
        try:
            from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshLog
            from datetime import timedelta
            for cfg in WatchFreshConfig.objects.order_by("-updated_at"):
                prog = get_program_by_id(program_id=cfg.program_id)
                pname = (getattr(prog, 'name', None) or getattr(prog, 'program_name', None) or cfg.program_id[:8]) if prog else cfg.program_id[:8]
                last_log = WatchFreshLog.objects.filter(config=cfg).order_by("-ran_at").first()
                last_run = last_log.ran_at if last_log else None
                next_run = (last_run + timedelta(minutes=cfg.interval_minutes)) if last_run else None
                recurring_tasks.append({
                    "name": f"{pname} — {cfg.job_type}",
                    "task": "Watch Fresh",
                    "interval": f"every {cfg.interval_minutes} minute{'s' if cfg.interval_minutes != 1 else ''}",
                    "last_run_at": last_run,
                    "next_run_at": next_run,
                    "enabled": cfg.status == "active",
                    "raw_name": "",
                })
        except Exception:
            pass

        context = {
            "scan_jobs": scan_jobs,
            "programs": programs,
            "bughound_logs": bughound_logs,
            "recurring_tasks": recurring_tasks,
            "total_scan": ScanJob.objects.count(),
            "total_bh": len(bughound_logs),
        }
        return render(request, "controlpanel/global_tracking.html", context=context)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class DeletePeriodicView(View):
    def post(self, request):
        try:
            data = json.loads(request.body)
            name = data.get("name", "")
            if not name:
                return JsonResponse({"message": "Task name required."}, status=400)
            from django_celery_beat.models import PeriodicTask
            deleted, _ = PeriodicTask.objects.filter(name=name).delete()
            if deleted:
                return JsonResponse({"message": "Recurring task removed."})
            return JsonResponse({"message": "Task not found."}, status=404)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class EventsView(View):
    PER_PAGE = 20

    def _get_newest_timestamp(self, category):
        from django.utils.timezone import make_aware
        from django.utils import timezone
        from bbpanel_watch.database.models import LiveSubdomains, Http

        if category == "lives":
            item = LiveSubdomains.objects.order_by("-created_date").first()
            if item and item.created_date:
                ts = item.created_date
                return make_aware(ts) if timezone.is_naive(ts) else ts
        elif category == "http":
            item = Http.objects.order_by("-last_update").first()
            if item and item.last_update:
                ts = item.last_update
                return make_aware(ts) if timezone.is_naive(ts) else ts
        elif category == "bughound":
            from django_app.apps.bughound.models import BughoundChange
            item = BughoundChange.objects.order_by("-created_at").first()
            if item and item.created_at:
                return item.created_at
        elif category == "bxss":
            from django_app.apps.bxss.models import Report
            item = Report.objects.order_by("-timestamp").first()
            if item and item.timestamp:
                return item.timestamp
        elif category == "webhook":
            from django_app.apps.webhook.models import HookHit
            item = HookHit.objects.order_by("-timestamp").first()
            if item and item.timestamp:
                return item.timestamp
        return None

    def _mark_viewed(self, request, category):
        viewed = request.session.get("event_viewed", {})
        from django.utils.timezone import now
        viewed[category] = now().isoformat()
        request.session["event_viewed"] = viewed

    def _get_unread_count(self, request, category):
        viewed = request.session.get("event_viewed", {})
        last_viewed = viewed.get(category)

        event_read = request.session.get("event_read", {})
        read_ids = event_read.get(category, [])
        read_count = len(read_ids)

        if not last_viewed:
            return max(0, self._get_total_count(category) - read_count)

        from django.utils.timezone import make_aware, is_naive
        from datetime import datetime
        try:
            last_dt = datetime.fromisoformat(last_viewed)
            if is_naive(last_dt):
                last_dt = make_aware(last_dt)
        except Exception:
            return 0

        # Count actual events newer than last_viewed
        new_count = self._get_new_count(category, last_dt)

        # Subtract individually read events
        return max(0, new_count - read_count)

    def _get_total_count(self, category):
        from bbpanel_watch.database.models import LiveSubdomains, Http
        if category == "lives":
            return LiveSubdomains.objects.count()
        elif category == "http":
            return Http.objects.count()
        elif category == "bughound":
            from django_app.apps.bughound.models import BughoundChange
            return BughoundChange.objects.count()
        elif category == "bxss":
            from django_app.apps.bxss.models import Report
            return Report.objects.count()
        elif category == "webhook":
            from django_app.apps.webhook.models import HookHit
            return HookHit.objects.count()
        return 0

    def _get_new_count(self, category, since_dt):
        from bbpanel_watch.database.models import LiveSubdomains, Http
        if category == "lives":
            return LiveSubdomains.objects(created_date__gt=since_dt.replace(tzinfo=None)).count()
        elif category == "http":
            return Http.objects(last_update__gt=since_dt.replace(tzinfo=None)).count()
        elif category == "bughound":
            from django_app.apps.bughound.models import BughoundChange
            return BughoundChange.objects.filter(created_at__gt=since_dt).count()
        elif category == "bxss":
            from django_app.apps.bxss.models import Report
            return Report.objects.filter(timestamp__gt=since_dt).count()
        elif category == "webhook":
            from django_app.apps.webhook.models import HookHit
            return HookHit.objects.filter(timestamp__gt=since_dt).count()
        return 0

    def _clear_all(self, request):
        from django.utils.timezone import now
        now_iso = now().isoformat()
        viewed = {k: now_iso for k in ["lives", "http", "bughound", "bxss", "webhook"]}
        request.session["event_viewed"] = viewed
        request.session["event_read"] = {}

    def _fetch_category(self, category, page=1):
        from django.utils.timezone import make_aware
        from django.utils import timezone
        from django.utils.http import urlencode
        from bbpanel_watch.database.models import LiveSubdomains, Http, Programs

        events = []
        total = 0

        if category == "lives":
            qs = LiveSubdomains.objects.order_by("-created_date")
            total = qs.count()
            for live in qs.skip((page - 1) * self.PER_PAGE).limit(self.PER_PAGE):
                prog = Programs.objects(program_name=live.program_name).first()
                ts = live.created_date
                if ts and timezone.is_naive(ts):
                    ts = make_aware(ts)
                base_url = reverse("controlpanel:data_detail", args=[str(prog.program_id), "lives"]) if prog else ""
                events.append({
                    "id": f"lives:{live.id}",
                    "timestamp": ts.isoformat() if ts else "",
                    "title": live.subdomain,
                    "description": f"New live subdomain · {live.program_name}",
                    "url": f"{base_url}?{urlencode({'subdomain': live.subdomain})}" if prog else "",
                })

        elif category == "http":
            qs = Http.objects.order_by("-last_update")
            total = qs.count()
            for http in qs.skip((page - 1) * self.PER_PAGE).limit(self.PER_PAGE):
                ts = http.last_update
                if ts and timezone.is_naive(ts):
                    ts = make_aware(ts)
                ct = http.created_date
                if ct and timezone.is_naive(ct):
                    ct = make_aware(ct)
                is_new = not ct or not ts or (ts - ct).total_seconds() < 5
                http_prog = Programs.objects(program_name=http.program_name).first()
                base_url = reverse("controlpanel:data_detail", args=[str(http_prog.program_id), "http"]) if http_prog else ""
                events.append({
                    "id": f"http:{http.id}",
                    "timestamp": ts.isoformat() if ts else "",
                    "title": http.subdomain if is_new else f"Change — {http.subdomain}",
                    "description": f"[{http.status_code}] {http.title or 'no title'} · {http.program_name}" if is_new else f"Updated HTTP service · {http.program_name}",
                    "url": f"{base_url}?{urlencode({'subdomain': http.subdomain})}" if http_prog else "",
                })

        elif category == "bughound":
            from django_app.apps.bughound.models import BughoundChange
            qs = BughoundChange.objects.all().order_by("-created_at")
            total = qs.count()
            for change in qs[(page - 1) * self.PER_PAGE:page * self.PER_PAGE]:
                events.append({
                    "id": f"bughound:{change.id}",
                    "timestamp": change.created_at.isoformat() if change.created_at else "",
                    "title": f"{change.platform.title()} — {change.program_name}",
                    "description": f"{change.change_type} change",
                    "url": reverse("bughound:change_detail", args=[change.id]),
                })

        elif category == "bxss":
            from django_app.apps.bxss.models import Report
            qs = Report.objects.all().order_by("-timestamp")
            total = qs.count()
            for report in qs[(page - 1) * self.PER_PAGE:page * self.PER_PAGE]:
                events.append({
                    "id": f"bxss:{report.id}",
                    "timestamp": report.timestamp.isoformat() if report.timestamp else "",
                    "title": "BXSS Hit",
                    "description": report.origin,
                    "url": reverse("dashboard:report_info_by_id", args=[report.id]),
                })

        elif category == "webhook":
            from django_app.apps.webhook.models import HookHit
            qs = HookHit.objects.all().order_by("-timestamp")
            total = qs.count()
            for hit in qs[(page - 1) * self.PER_PAGE:page * self.PER_PAGE]:
                events.append({
                    "id": f"webhook:{hit.id}",
                    "timestamp": hit.timestamp.isoformat() if hit.timestamp else "",
                    "title": f"{hit.requestMethod} {hit.requestedUrl}",
                    "description": f"IP: {hit.requestIp}",
                    "url": reverse("dashboard:log_details", args=[hit.id]),
                })

        return events, total

    def get(self, request):
        from django.utils.timezone import make_aware
        from django.utils import timezone
        from bbpanel_watch.database.models import LiveSubdomains, Http, Programs
        from django.shortcuts import redirect

        # Clear all events
        if request.GET.get("clear") == "1":
            self._clear_all(request)
            return redirect("controlpanel:events")

        category = request.GET.get("category") or ""
        api = request.GET.get("api") == "1"
        page = max(1, int(request.GET.get("page", 1)))

        # Category overview counts and unread status
        categories = {
            "lives": {"label": "Live Subdomains", "icon": "bg-cyan-500"},
            "http": {"label": "HTTP Services", "icon": "bg-orange-500"},
            "bughound": {"label": "Program Changes", "icon": "bg-purple-500"},
            "bxss": {"label": "BXSS Reports", "icon": "bg-emerald-500"},
            "webhook": {"label": "Webhook Hits", "icon": "bg-amber-500"},
        }

        for key in categories:
            categories[key]["count"] = self._get_total_count(key)
            categories[key]["unread"] = self._get_unread_count(request, key)

        # API response for load more
        if api and category and category in categories:
            events, total = self._fetch_category(category, page)
            has_more = page * self.PER_PAGE < total
            return JsonResponse({"events": events, "has_more": has_more, "page": page})

        # Regular page: if category specified, fetch first page and mark as viewed
        active_events = []
        total_count = 0
        if category and category in categories:
            active_events, total_count = self._fetch_category(category, 1)
            self._mark_viewed(request, category)

        return render(request, "controlpanel/events.html", {
            "categories": categories,
            "active_category": category,
            "events": active_events,
            "total_count": total_count,
            "per_page": self.PER_PAGE,
            "has_more": self.PER_PAGE < total_count,
        })

    def post(self, request):
        import json
        data = json.loads(request.body)
        category = data.get("category")
        event_id = data.get("event_id")
        if not category or not event_id:
            return JsonResponse({"ok": False}, status=400)
        event_read = request.session.setdefault("event_read", {})
        if category not in event_read:
            event_read[category] = []
        if event_id not in event_read[category]:
            event_read[category].append(event_id)
            # Cap at 2000 to prevent unbounded growth
            if len(event_read[category]) > 2000:
                event_read[category] = event_read[category][-2000:]
        request.session.modified = True
        return JsonResponse({"ok": True})


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class WatchFreshView(View):
    template_name = "controlpanel/watch_fresh.html"

    def get(self, request):
        from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshLog
        from bbpanel_watch.database.models import Programs, Subdomains, LiveSubdomains

        configs_qs = WatchFreshConfig.objects.all().order_by("-updated_at")
        configured_pids = set(configs_qs.values_list("program_id", flat=True))

        configured_list = []
        unconfigured_list = []
        all_programs = {str(p.program_id): p for p in Programs.objects.all()}

        for pid in configured_pids:
            prog = all_programs.get(pid)
            if not prog:
                continue
            configs = {c.job_type: c for c in WatchFreshConfig.objects.filter(program_id=pid)}
            for jt in ("live", "http"):
                cfg = configs.get(jt)
                if cfg:
                    if cfg.job_type == "live":
                        last_log = WatchFreshLog.objects.filter(config=cfg).order_by("-ran_at").first()
                        cfg._last_log = last_log
                    else:
                        last_log = WatchFreshLog.objects.filter(config=cfg).order_by("-ran_at").first()
                        cfg._last_log = last_log
            configured_list.append({
                "program_id": pid,
                "program_name": prog.program_name,
                "icon": prog.url.get("icon_url", "") if hasattr(prog, "url") else "",
                "live": configs.get("live"),
                "http": configs.get("http"),
            })

        for pid, prog in all_programs.items():
            if pid not in configured_pids:
                unconfigured_list.append({
                    "program_id": pid,
                    "program_name": prog.program_name,
                    "icon": prog.url.get("icon_url", "") if hasattr(prog, "url") else "",
                })

        active_count = configs_qs.filter(status="active").count()

        return render(request, self.template_name, {
            "configured": configured_list,
            "unconfigured": unconfigured_list,
            "active_count": active_count,
            "total_configured": len(configured_list),
        })

    def post(self, request):
        from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshTarget
        from bbpanel_watch.database.models import Subdomains, LiveSubdomains
        import json

        try:
            data = json.loads(request.body)
        except (json.JSONDecodeError, TypeError):
            return JsonResponse({"ok": False, "error": "invalid JSON"}, status=400)

        action = data.get("action")

        if action == "activate":
            program_id = data.get("program_id")
            job_type = data.get("job_type")
            mode = data.get("mode")
            interval = int(data.get("interval", 60))
            max_per_run = int(data.get("max_per_run", 500))
            selected_assets = data.get("assets", [])

            if not program_id or job_type not in ("live", "http") or mode not in ("auto", "manual"):
                return JsonResponse({"ok": False, "error": "invalid params"}, status=400)

            cfg = WatchFreshConfig.objects.filter(program_id=program_id, job_type=job_type).first()
            if not cfg:
                cfg = WatchFreshConfig.objects.create(
                    program_id=program_id, job_type=job_type,
                    mode=mode, interval_minutes=interval, max_per_run=max_per_run,
                )
            cfg.mode = mode
            cfg.interval_minutes = max(1, min(interval, 1440))
            cfg.max_per_run = max(10, min(max_per_run, 10000))
            cfg.status = "active"
            cfg.last_cursor = None
            cfg.last_run_at = None
            cfg.save(update_fields=["mode", "interval_minutes", "max_per_run", "status", "last_cursor", "last_run_at"])

            if mode == "manual" and selected_assets:
                cfg.targets.all().delete()
                now_dt = now()
                for val in selected_assets:
                    cfg.targets.create(value=val, discovered_at=now_dt)

            from django_app.apps.controlpanel.tasks.watch_fresh import run_watch_fresh
            if mode == "manual":
                tids = [str(t.id) for t in cfg.targets.filter(status="active")]
                run_watch_fresh.delay(str(cfg.id), target_ids=tids)
            else:
                run_watch_fresh.delay(str(cfg.id))

            return JsonResponse({"ok": True, "config_id": str(cfg.id)})

        elif action == "deactivate":
            program_id = data.get("program_id")
            job_type = data.get("job_type")
            if not program_id or job_type not in ("live", "http"):
                return JsonResponse({"ok": False, "error": "program_id and job_type required"}, status=400)
            cfgs = WatchFreshConfig.objects.filter(program_id=program_id, job_type=job_type)
            if not cfgs.exists():
                return JsonResponse({"ok": False, "error": "not found"}, status=404)
            for cfg in cfgs:
                cfg.status = "disabled"
                cfg.last_cursor = None
                cfg.save(update_fields=["status", "last_cursor"])
            return JsonResponse({"ok": True})

        elif action == "update_interval":
            program_id = data.get("program_id")
            job_type = data.get("job_type")
            cfg = WatchFreshConfig.objects.filter(program_id=program_id, job_type=job_type).first()
            if not cfg:
                return JsonResponse({"ok": False, "error": "not found"}, status=404)
            val = int(data.get("value", 60))
            cfg.interval_minutes = max(1, min(val, 1440))
            cfg.save(update_fields=["interval_minutes"])
            return JsonResponse({"ok": True, "interval_minutes": cfg.interval_minutes})

        elif action == "update_max_per_run":
            program_id = data.get("program_id")
            job_type = data.get("job_type")
            cfg = WatchFreshConfig.objects.filter(program_id=program_id, job_type=job_type).first()
            if not cfg:
                return JsonResponse({"ok": False, "error": "not found"}, status=404)
            val = int(data.get("value", 500))
            cfg.max_per_run = max(10, min(val, 10000))
            cfg.save(update_fields=["max_per_run"])
            return JsonResponse({"ok": True, "max_per_run": cfg.max_per_run})

        elif action == "fetch_assets":
            program_id = data.get("program_id")
            job_type = data.get("job_type")
            search = data.get("search", "")
            from bbpanel_watch.database.models import Programs
            prog = Programs.objects(program_id=program_id).first()
            if not prog:
                return JsonResponse({"ok": False, "error": "program not found"}, status=404)

            from datetime import timedelta
            cutoff = now() - timedelta(hours=24)
            cutoff_naive = cutoff.replace(tzinfo=None)

            if job_type == "live":
                qs = Subdomains.objects(program_name=prog.program_name, created_date__gt=cutoff_naive)
            else:
                qs = LiveSubdomains.objects(program_name=prog.program_name, created_date__gt=cutoff_naive)
            if search:
                qs = qs(subdomain__icontains=search)
            items = [
                {"value": s.subdomain, "discovered_at": s.created_date.isoformat() if s.created_date else None}
                for s in qs.order_by("-created_date").limit(500)
            ]
            return JsonResponse({"ok": True, "assets": items})

        return JsonResponse({"ok": False, "error": "unknown action"}, status=400)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class WatchFreshDetailView(View):
    template_name = "controlpanel/watch_fresh_detail.html"

    def get(self, request, log_id):
        from django_app.apps.controlpanel.models import WatchFreshLog, WatchFreshConfig, WatchFreshTarget
        from bbpanel_watch.database.models import Programs

        try:
            log = WatchFreshLog.objects.get(id=log_id)
        except WatchFreshLog.DoesNotExist:
            return HttpResponseNotFound("Log not found")

        cfg = log.config
        prog = Programs.objects(program_id=cfg.program_id).first()
        program_name = prog.program_name if prog else cfg.program_id

        # Gather related logs and targets for context
        recent_logs = WatchFreshLog.objects.filter(config=cfg).order_by("-ran_at")[:20]
        targets = WatchFreshTarget.objects.filter(config=cfg, status="active")

        targeted_assets = log.targeted_assets or []

        scan_results = []
        if targeted_assets:
            if cfg.job_type == "live":
                from bbpanel_watch.database.models.live_subdomain import LiveSubdomains
                qs = LiveSubdomains.objects(
                    program_name=program_name,
                    subdomain__in=targeted_assets,
                ).order_by("-last_update")
                for s in qs:
                    scan_results.append({
                        "asset": s.subdomain,
                        "ips": s.ips or [],
                        "providers": s.providers or [],
                        "created_date": s.created_date.isoformat() if s.created_date else None,
                        "last_update": s.last_update.isoformat() if s.last_update else None,
                    })
            elif cfg.job_type == "http":
                from bbpanel_watch.database.models.http import Http
                qs = Http.objects(
                    program_name=program_name,
                    subdomain__in=targeted_assets,
                ).order_by("-last_update")
                for s in qs:
                    scan_results.append({
                        "asset": s.subdomain,
                        "ips": s.ips or [],
                        "url": s.url or "",
                        "title": s.title or "",
                        "status_code": s.status_code or "",
                        "tech": s.tech or [],
                        "created_date": s.created_date.isoformat() if s.created_date else None,
                        "last_update": s.last_update.isoformat() if s.last_update else None,
                    })

        context = {
            "log": log,
            "config": cfg,
            "program_name": program_name,
            "recent_logs": recent_logs,
            "target_count": targets.count(),
            "targeted_assets": targeted_assets,
            "scan_results": scan_results,
            "job_type": cfg.job_type,
        }
        return render(request, self.template_name, context=context)


@method_decorator(
    login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch"
)
class WatchFreshConfigDetailView(View):
    template_name = "controlpanel/watch_fresh_config_detail.html"

    def get(self, request, program_id):
        from django_app.apps.controlpanel.models import WatchFreshConfig, WatchFreshLog, WatchFreshTarget
        from bbpanel_watch.database.models import Programs

        pid = str(program_id)
        prog = Programs.objects(program_id=program_id).first()
        program_name = prog.program_name if prog else pid

        configs = {c.job_type: c for c in WatchFreshConfig.objects.filter(program_id=pid)}
        jobs = []
        for jt in ("live", "http"):
            cfg = configs.get(jt)
            if not cfg:
                continue
            logs = list(WatchFreshLog.objects.filter(config=cfg).order_by("-ran_at")[:15])
            targets = list(WatchFreshTarget.objects.filter(config=cfg, status="active"))
            jobs.append({
                "config": cfg,
                "logs": logs,
                "targets": targets,
            })

        total_logs = WatchFreshLog.objects.filter(config__program_id=pid).count()

        return render(request, self.template_name, {
            "program_name": program_name,
            "program_id": pid,
            "jobs": jobs,
            "total_logs": total_logs,
        })