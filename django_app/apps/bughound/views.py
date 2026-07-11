from django.shortcuts import render
from django.views import View
from django.http import JsonResponse, HttpResponseNotFound
from django.urls import reverse_lazy
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
import json, os, sys
import threading
import importlib

BUGHOUND_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', 'BugHound'))


def _ensure_path():
    parent = os.path.dirname(BUGHOUND_ROOT)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    if BUGHOUND_ROOT not in sys.path:
        sys.path.insert(0, BUGHOUND_ROOT)


def _bh_connect():
    from mongoengine import connect, disconnect
    try:
        disconnect(alias="default")
    except Exception:
        pass
    connect(db="bbpanel-watch", host="watch-mongo", port=27017, alias="default")


PLATFORM_MAP = {
    "hackerone": ("retrieve_hackerone_programs", "HackerOne", "WATCH_HACKERONE"),
    "bugcrowd": ("retrieve_bugcrowd_programs", "Bugcrowd", "WATCH_BUGCROWD"),
    "intigriti": ("retrieve_intigriti_programs", "Intigriti", "WATCH_INTIGRITI"),
    "yeswehack": ("retrieve_yeswehack_programs", "YesWeHack", "WATCH_YESWEHACK"),
}


def _get_program_count(platform_key):
    try:
        from mongoengine.connection import get_db
        db = get_db()
        collection_map = {
            "hackerone": "hackerone_program",
            "bugcrowd": "bugcrowd_program",
            "intigriti": "intigriti_program",
            "yeswehack": "yeswehack_program",
        }
        coll = collection_map.get(platform_key)
        if coll:
            return db[coll].count_documents({})
        return 0
    except Exception:
        return 0


def _bh_settings():
    from django_app.apps.controlpanel.models import GlobalSetting
    return {
        "WATCH_HACKERONE": GlobalSetting.get("bh_watch_h1") or "True",
        "WATCH_BUGCROWD": GlobalSetting.get("bh_watch_bc") or "True",
        "WATCH_INTIGRITI": GlobalSetting.get("bh_watch_it") or "False",
        "WATCH_YESWEHACK": GlobalSetting.get("bh_watch_ywh") or "False",
        "WATCH_VDP": GlobalSetting.get("bh_watch_vdp") or "True",
        "HACKERONE_USERNAME": GlobalSetting.get("bh_h1_username") or "",
        "HACKERONE_TOKEN": GlobalSetting.get("bh_h1_token") or "",
        "INTIGRITI_TOKEN": GlobalSetting.get("bh_intigriti_token") or "",
        "NOTIFY": GlobalSetting.get("bh_notify") or "False",
        "DISCORD_WEBHOOK": GlobalSetting.get("bughound_discord_webhook_url") or "",
        "TELEGRAM_TOKEN": GlobalSetting.get("bh_telegram_token") or "",
        "TELEGRAM_CHAT_ID": GlobalSetting.get("bh_telegram_chat_id") or "",
    }


def _get_bughound_logs(limit=10):
    try:
        from django_app.apps.bughound.models import BughoundLog
        return list(BughoundLog.objects.all().order_by("-created_at")[:limit])
    except Exception:
        return []


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundIndex(View):
    def get(self, request):
        platforms = []
        for key, (fn_name, label, _) in PLATFORM_MAP.items():
            count = _get_program_count(key)
            platforms.append({"key": key, "label": label, "count": count})
        logs = _get_bughound_logs(10)

        bh_stats = {"completed": 0, "failed": 0, "queued": 0, "running": 0, "stopped": 0}
        for log in logs:
            key = "completed" if log.status == "success" else log.status
            if key in bh_stats:
                bh_stats[key] += 1

        return render(request, "bughound/index.html", {
            "platforms": platforms,
            "logs": logs,
            "bh_stats": bh_stats,
        })


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundPrograms(View):
    PAGE_SIZE = 12

    def get(self, request, platform):
        if platform not in PLATFORM_MAP:
            return HttpResponseNotFound("Platform not found.")

        search = request.GET.get("search", "").strip()
        page = int(request.GET.get("page", 1))
        limit = int(request.GET.get("limit", self.PAGE_SIZE))
        skip = (page - 1) * limit

        programs = []
        total = 0
        try:
            from mongoengine.connection import get_db
            import re
            db = get_db()
            collection_map = {
                "hackerone": "hackerone_program",
                "bugcrowd": "bugcrowd_program",
                "intigriti": "intigriti_program",
                "yeswehack": "yeswehack_program",
            }
            coll = collection_map.get(platform)
            if coll:
                query = {}
                if search:
                    query["$or"] = [
                        {"name": re.compile(search, re.IGNORECASE)},
                        {"title": re.compile(search, re.IGNORECASE)},
                        {"attributes.name": re.compile(search, re.IGNORECASE)},
                        {"attributes.handle": re.compile(search, re.IGNORECASE)},
                    ]

                total = db[coll].count_documents(query)
                cursor = db[coll].find(query).skip(skip).limit(limit)

                for doc in cursor:
                    doc["_id"] = str(doc["_id"])
                    if not doc.get("program_id"):
                        doc["program_id"] = doc["_id"]
                    doc["display_name"] = (
                        doc.get("name")
                        or doc.get("title")
                        or (doc.get("attributes") or {}).get("name")
                        or (doc.get("attributes") or {}).get("handle")
                        or doc.get("program_id", "")
                    )
                    doc["platform_category"] = doc.get("category") or doc.get("accessStatus") or doc.get("status") or platform
                    doc["card_logo"] = (
                        doc.get("logoUrl")
                        or (doc.get("attributes") or {}).get("profile_picture")
                        or (doc.get("attributes") or {}).get("logo")
                        or ""
                    )
                    if platform == "hackerone":
                        attrs = doc.get("attributes", {})
                        scopes = (doc.get("relationships") or {}).get("structured_scopes", [])
                        doc["card_bounty"] = "RDP" if attrs.get("offers_bounties") else "VDP"
                        doc["card_state"] = (attrs.get("submission_state") or attrs.get("state") or "unknown").replace("_", " ").title()
                        doc["card_scope_in"] = sum(1 for s in scopes if s.get("attributes", {}).get("eligible_for_submission"))
                        doc["card_scope_out"] = sum(1 for s in scopes if not s.get("attributes", {}).get("eligible_for_submission"))
                    elif platform == "bugcrowd":
                        groups = doc.get("target_groups", [])
                        engagement = doc.get("productEngagementType") or {}
                        rewards = doc.get("rewardSummary") or {}
                        has_bounty = (
                            engagement.get("label") == "Bug Bounty"
                            or bool(rewards.get("minReward"))
                            or (doc.get("category") not in ("vdp", "VDP", None))
                        )
                        doc["card_bounty"] = "RDP" if has_bounty else "VDP"
                        doc["card_state"] = (doc.get("accessStatus") or "unknown").title()
                        doc["card_scope_in"] = sum(len(g.get("targets", [])) for g in groups if g.get("inScope"))
                        doc["card_scope_out"] = sum(len(g.get("targets", [])) for g in groups if not g.get("inScope"))
                    elif platform == "intigriti":
                        doc["card_logo"] = ""
                        doc["card_bounty"] = "RDP" if float(doc.get("maxBounty", 0) or 0) > 0 else "VDP"
                        doc["card_state"] = doc.get("status") or doc.get("confidentialityLevel") or "unknown"
                        domains = doc.get("domains", [])
                        doc["card_scope_in"] = sum(1 for d in domains if d.get("tier", "") != "No Bounty")
                        doc["card_scope_out"] = sum(1 for d in domains if d.get("tier", "") == "No Bounty")
                    elif platform == "yeswehack":
                        doc["card_logo"] = doc.get("tumbnail_url") or doc.get("logoUrl") or ""
                        doc["card_bounty"] = "RDP" if doc.get("bounty") else "VDP"
                        doc["card_state"] = "Active" if not doc.get("disabled") and not doc.get("archived") else "Inactive"
                        scopes = doc.get("scopes", [])
                        doc["card_scope_in"] = sum(1 for s in scopes if s.get("scope_type") != "out_of_scope")
                        doc["card_scope_out"] = sum(1 for s in scopes if s.get("scope_type") == "out_of_scope")
                    else:
                        doc["card_bounty"] = "—"
                        doc["card_state"] = "—"
                        doc["card_scope_in"] = 0
                        doc["card_scope_out"] = 0
                    programs.append(doc)
        except Exception as e:
            programs = [{"program_id": "Error", "display_name": str(e)}]

        total_pages = max(1, (total + limit - 1) // limit)

        return render(request, "bughound/programs.html", {
            "platform": PLATFORM_MAP[platform][1],
            "platform_key": platform,
            "programs": programs,
            "total": total,
            "page": page,
            "total_pages": total_pages,
            "search": search,
            "prev_page": page - 1 if page > 1 else None,
            "next_page": page + 1 if page < total_pages else None,
        })


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundProgramDetail(View):
    COLLECTION_MAP = {
        "hackerone": "hackerone_program",
        "bugcrowd": "bugcrowd_program",
        "intigriti": "intigriti_program",
        "yeswehack": "yeswehack_program",
    }

    def get(self, request, platform, program_id):
        if platform not in self.COLLECTION_MAP:
            return HttpResponseNotFound("Platform not found.")

        try:
            from mongoengine.connection import get_db
            db = get_db()
            coll = self.COLLECTION_MAP[platform]
            from bson import ObjectId
            doc = db[coll].find_one({"program_id": program_id})
            if not doc:
                doc = db[coll].find_one({"_id": program_id})
            if not doc:
                return HttpResponseNotFound("Program not found.")

            doc["_id"] = str(doc["_id"])
            if platform == "hackerone":
                attrs = doc.get("attributes", {})
                doc["platform_url"] = f"https://hackerone.com/{attrs.get('handle', '')}"
                doc["display_name"] = attrs.get("name") or attrs.get("handle") or doc.get("program_id", "")
                doc["detail_logo"] = attrs.get("profile_picture", "")
                doc["detail_bounty"] = "Yes (RDP)" if attrs.get("offers_bounties") else "No (VDP)"
                doc["detail_state"] = (attrs.get("submission_state") or attrs.get("state") or "unknown").replace("_", " ").title()
                doc["detail_triage"] = "Yes" if attrs.get("triage_active") else "No"
                doc["detail_currency"] = attrs.get("currency", "—").upper()
                doc["detail_handle"] = attrs.get("handle", "—")
                scopes = (doc.get("relationships") or {}).get("structured_scopes", [])
                doc["scopes"] = [{
                    "asset": s.get("attributes", {}).get("asset_identifier", "—"),
                    "type": s.get("attributes", {}).get("asset_type", "—"),
                    "eligible": s.get("attributes", {}).get("eligible_for_submission", False),
                    "bounty": s.get("attributes", {}).get("eligible_for_bounty", False),
                    "severity": s.get("attributes", {}).get("max_severity", "—"),
                    "instruction": s.get("attributes", {}).get("instruction") or "",
                } for s in scopes]
                doc["scope_in_count"] = sum(1 for s in doc["scopes"] if s["eligible"])
                doc["scope_out_count"] = len(doc["scopes"]) - doc["scope_in_count"]
            elif platform == "bugcrowd":
                doc["display_name"] = doc.get("name") or doc.get("program_id", "")
                doc["platform_url"] = doc.get("briefUrl", "")
                doc["detail_logo"] = doc.get("logoUrl", "")
                engagement = doc.get("productEngagementType") or {}
                rewards = doc.get("rewardSummary") or {}
                has_bounty = (
                    engagement.get("label") == "Bug Bounty"
                    or bool(rewards.get("minReward"))
                    or (doc.get("category") not in ("vdp", "VDP", None))
                )
                doc["detail_bounty"] = "Yes (RDP)" if has_bounty else "No (VDP)"
                doc["detail_state"] = (doc.get("accessStatus") or "unknown").title()
                doc["detail_handle"] = doc.get("briefUrl", "").replace("https://bugcrowd.com/", "")
                groups = doc.get("target_groups", [])
                doc["scopes"] = []
                for g in groups:
                    for t in (g.get("targets") or []):
                        doc["scopes"].append({
                            "asset": t.get("name") or t.get("uri", "—"),
                            "type": t.get("category", "—"),
                            "eligible": g.get("inScope", False),
                            "group": g.get("name", ""),
                        })
                doc["scope_in_count"] = sum(1 for s in doc["scopes"] if s["eligible"])
                doc["scope_out_count"] = len(doc["scopes"]) - doc["scope_in_count"]
            elif platform == "intigriti":
                doc["display_name"] = doc.get("name") or doc.get("program_id", "")
                doc["platform_url"] = doc.get("program_url", "")
                doc["detail_logo"] = ""
                doc["detail_bounty"] = "Yes (RDP)" if float(doc.get("maxBounty", 0) or 0) > 0 else "No (VDP)"
                doc["detail_state"] = doc.get("status") or doc.get("confidentialityLevel") or "unknown"
                doc["detail_handle"] = doc.get("program_id", "")[:12]
                domains = doc.get("domains", [])
                doc["scopes"] = []
                for d in domains:
                    doc["scopes"].append({
                        "asset": d.get("endpoint", "—"),
                        "type": d.get("type", "—"),
                        "eligible": d.get("tier", "") != "No Bounty",
                        "tier": d.get("tier", ""),
                    })
                doc["scope_in_count"] = sum(1 for s in doc["scopes"] if s["eligible"])
                doc["scope_out_count"] = len(doc["scopes"]) - doc["scope_in_count"]
            elif platform == "yeswehack":
                doc["display_name"] = doc.get("title") or doc.get("slug") or doc.get("program_id", "")
                doc["platform_url"] = f"https://yeswehack.com/programs/{doc.get('slug', '')}"
                doc["detail_logo"] = doc.get("tumbnail_url") or doc.get("logoUrl", "")
                doc["detail_bounty"] = "Yes (RDP)" if doc.get("bounty") else "No (VDP)"
                doc["detail_state"] = "Active" if not doc.get("disabled") and not doc.get("archived") else "Inactive"
                doc["detail_handle"] = doc.get("slug", "")
                scopes = doc.get("scopes", [])
                doc["scopes"] = [{"asset": s.get("scope", "—"), "type": s.get("scope_type", "—"), "eligible": s.get("scope_type") != "out_of_scope"} for s in scopes]
                doc["scope_in_count"] = sum(1 for s in doc["scopes"] if s["eligible"])
                doc["scope_out_count"] = len(doc["scopes"]) - doc["scope_in_count"]
            else:
                doc["display_name"] = doc.get("name") or doc.get("title") or doc.get("program_id", "")
                doc["platform_url"] = doc.get("briefUrl") or doc.get("url") or ""
                doc["detail_logo"] = doc.get("logoUrl", "")
                doc["detail_bounty"] = "—"
                doc["detail_state"] = "—"
                doc["detail_handle"] = "—"
                doc["scopes"] = []
                doc["scope_in_count"] = 0
                doc["scope_out_count"] = 0

            return render(request, "bughound/program_detail.html", {
                "platform": platform,
                "platform_name": PLATFORM_MAP.get(platform, (None, platform.title(), ""))[1],
                "program": doc,
            })
        except Exception as e:
            from django.http import HttpResponseServerError
            return HttpResponseServerError(str(e))


_bughound_running = {}


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundFetch(View):
    def post(self, request):
        from django_app.apps.bughound.models import BughoundLog
        from django.utils.timezone import now
        import io, traceback

        log_entry = BughoundLog.objects.create(status="running", log_output="Starting fetch...\n")

        _stop_event = threading.Event()
        _bughound_running[log_entry.id] = _stop_event

        def fetch_all():
            capture = io.StringIO()
            old_stdout, old_stderr = sys.stdout, sys.stderr
            sys.stdout = sys.stderr = capture

            import threading as _threading
            _stop_flush = False

            def _flush_capture():
                if _stop_flush:
                    return
                try:
                    val = capture.getvalue()
                    if val and val != log_entry.log_output.split("---\n")[-1] if "---\n" in log_entry.log_output else val != (log_entry.log_output or ""):
                        log_entry.log_output = (log_entry.log_output or "") + "\n---\n" + val
                        log_entry.save()
                except Exception:
                    pass
                if not _stop_flush:
                    _threading.Timer(2.0, _flush_capture).start()

            _flush_timer = _threading.Timer(2.0, _flush_capture)
            _flush_timer.start()

            try:
                from django_app.apps.controlpanel.models import GlobalSetting, ScanJob
                max_active = int(GlobalSetting.get("max_active_jobs", 1))
                active_count = ScanJob.objects.filter(status="running").count()
                if active_count >= max_active:
                    log_entry.log_output += f"Queue check: {active_count} active scan jobs (limit {max_active}), deferring.\n"
                    log_entry.status = "queued"
                    log_entry.save()
                    sys.stdout, sys.stderr = old_stdout, old_stderr
                    return

                _ensure_path()
                _bh_connect()
                log_entry.log_output += "[2/3] MongoDB connected. Importing fetch modules...\n"
                log_entry.save()

                import os as _os
                for k, v in _bh_settings().items():
                    _os.environ[k] = str(v)
                for k in list(sys.modules.keys()):
                    if k.startswith("BugHound.fetch_programs") or k.startswith("config"):
                        del sys.modules[k]

                from BugHound.fetch_programs.api import get_programs_api

                active = []
                for plat in [("HackerOne","WATCH_HACKERONE"), ("Bugcrowd","WATCH_BUGCROWD"), ("Intigriti","WATCH_INTIGRITI"), ("YesWeHack","WATCH_YESWEHACK")]:
                    if _os.environ.get(plat[1], "false").lower() == "true":
                        active.append(plat[0])
                active_str = ", ".join(active) if active else "none enabled"
                log_entry.log_output += f"[3/3] Fetching from: {active_str}\n"
                log_entry.save()

                if _stop_event.is_set():
                    log_entry.log_output += "\n[Stopped by user before fetch started]\n"
                    log_entry.status = "stopped"
                    log_entry.save()
                    sys.stdout, sys.stderr = old_stdout, old_stderr
                    return

                get_programs_api()

                raw_capture = capture.getvalue()
                filtered_lines = []
                change_count = 0
                skipped_errors = 0
                error_set = set()
                for line in raw_capture.split("\n"):
                    stripped = line.strip()
                    if not stripped:
                        continue
                    if "has changed." in stripped:
                        filtered_lines.append(stripped)
                        change_count += 1
                    elif "ERROR" in stripped and "Error processing" in stripped:
                        err_key = stripped.split("program ")[-1].split(":")[0].strip() if "program " in stripped else stripped
                        if err_key not in error_set:
                            error_set.add(err_key)
                            skipped_errors += 1
                    elif "crawled" in stripped.lower() and "successfully" in stripped.lower():
                        filtered_lines.append(stripped)
                if change_count:
                    filtered_lines.append(f"  >> {change_count} program(s) had changes")
                if skipped_errors:
                    filtered_lines.append(f"  ({skipped_errors} programs had processing errors)")
                log_entry.log_output += "\n".join(filtered_lines) + "\n\n" if filtered_lines else ""

                if _stop_event.is_set():
                    log_entry.log_output += "\n[Stopped by user after fetch]\n"
                    log_entry.status = "stopped"
                    log_entry.save()
                else:
                    from mongoengine.connection import get_db
                    db = get_db()
                    for coll, label in [("hackerone_program", "HackerOne"), ("bugcrowd_program","Bugcrowd"), ("intigriti_program","Intigriti"), ("yeswehack_program","YesWeHack")]:
                        c = db[coll].count_documents({}) if coll in db.list_collection_names() else "?"
                        log_entry.log_output += f"  {label}: {c} programs\n"
                        log_entry.save()
                    log_entry.status = "success"
            except Exception as e:
                log_entry.log_output += capture.getvalue() + f"\nERROR: {e}\n{traceback.format_exc()}\n"
                log_entry.status = "failed"
                log_entry.save()
            finally:
                _stop_flush = True
                sys.stdout, sys.stderr = old_stdout, old_stderr
                _bughound_running.pop(log_entry.id, None)
                log_entry.refresh_from_db()
                if log_entry.status not in ("failed", "stopped"):
                    log_entry.finished_at = now()
                output = log_entry.log_output or ""
                log_entry.log_output = output.replace("\n---\n", "\n")
                log_entry.save()

        t = threading.Thread(target=fetch_all, daemon=True)
        t.start()
        return JsonResponse({"message": "Fetch started."})


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundLogs(View):
    def get(self, request):
        logs = _get_bughound_logs(50)
        if request.GET.get("format") == "json":
            return JsonResponse([{
                "id": l.id, "status": l.status,
                "log_output": l.log_output,
                "summary": _log_summary(l),
                "created_at": l.created_at,
                "finished_at": l.finished_at,
            } for l in logs], safe=False)
        bh_running = sum(1 for l in logs if l.status == "running")
        return render(request, "bughound/logs.html", {"logs": logs, "running_jobs": bh_running})


def _log_summary(log):
    if log.status == "running":
        return "Fetch in progress..."
    if log.status == "queued":
        return "Waiting for resources"
    if log.status == "stopped":
        return "Stopped by user"
    if log.status == "failed":
        output = log.log_output or ""
        lines = [x for x in output.split("\n") if "ERROR" in x or "Error" in x]
        return lines[0][:100] if lines else "Fetch failed"
    return "Fetch completed"


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundLogAction(View):
    def post(self, request, log_id):
        try:
            from django_app.apps.bughound.models import BughoundLog
            from django.utils.timezone import now
            log = BughoundLog.objects.get(id=log_id)
            if log.status == "running":
                stop_event = _bughound_running.get(log_id)
                if stop_event:
                    stop_event.set()
                if log.celery_task_id:
                    from celery import current_app
                    current_app.control.revoke(log.celery_task_id, terminate=True)
                log.status = "stopped"
                log.log_output = (log.log_output or "") + "\n[Stopped by user]"
                log.finished_at = now()
                log.save()
                return JsonResponse({"message": "Job stopped."})
            return JsonResponse({"message": f"Cannot stop job with status {log.status}."}, status=400)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)

    def delete(self, request, log_id):
        try:
            from django_app.apps.bughound.models import BughoundLog
            log = BughoundLog.objects.get(id=log_id)
            if log.status == "queued":
                log.delete()
                return JsonResponse({"message": "Queued job removed."})
            return JsonResponse({"message": f"Cannot remove job with status {log.status}."}, status=400)
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundStats(View):
    def get(self, request):
        from mongoengine.connection import get_db
        db = get_db()
        data = {
            "bugcrowd": db.bugcrowd_program.count_documents({}),
            "hackerone": db.hackerone_program.count_documents({}),
            "intigriti": db.intigriti_program.count_documents({}),
            "yeswehack": db.yeswehack_program.count_documents({}),
        }
        return JsonResponse(data)


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundChanges(View):
    PAGE_SIZE = 25

    def get(self, request):
        from django_app.apps.bughound.models import BughoundChange
        try:
            page = int(request.GET.get("page", 1))
        except (TypeError, ValueError):
            page = 1
        if page < 1:
            page = 1

        total = BughoundChange.objects.count()
        total_pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if page > total_pages:
            page = total_pages
        skip = (page - 1) * self.PAGE_SIZE

        changes = BughoundChange.objects.all()[skip:skip + self.PAGE_SIZE]
        recent = BughoundChange.objects.values("created_at").order_by("-created_at").first()
        last_fetch = recent["created_at"].strftime("%Y-%m-%d %H:%M") if recent else "Never"
        return render(request, "bughound/changes.html", {
            "changes": changes,
            "last_fetch": last_fetch,
            "page": page,
            "total_pages": total_pages,
            "total": total,
        })


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundChangeDetail(View):
    def get(self, request, change_id):
        from django_app.apps.bughound.models import BughoundChange
        from django.http import Http404
        try:
            change = BughoundChange.objects.get(id=change_id)
        except BughoundChange.DoesNotExist:
            raise Http404("Change not found.")
        return render(request, "bughound/change_detail.html", {"change": change})


@method_decorator(login_required(login_url=reverse_lazy("dashboard:root")), name="dispatch")
class BughoundSettings(View):
    def get(self, request):
        from django_app.apps.controlpanel.models import GlobalSetting
        settings = {
            "mode": GlobalSetting.get("bh_mode") or "api",
            "notify": GlobalSetting.get("bh_notify") or "False",
            "discord_webhook": GlobalSetting.get("bughound_discord_webhook_url") or "",
            "telegram_token": GlobalSetting.get("bh_telegram_token") or "",
            "telegram_chat_id": GlobalSetting.get("bh_telegram_chat_id") or "",
            "h1_username": GlobalSetting.get("bh_h1_username") or "",
            "h1_token": GlobalSetting.get("bh_h1_token") or "",
            "intigriti_token": GlobalSetting.get("bh_intigriti_token") or "",
            "watch_hackerone": (GlobalSetting.get("bh_watch_h1") or "True").lower() == "true",
            "watch_bugcrowd": (GlobalSetting.get("bh_watch_bc") or "True").lower() == "true",
            "watch_intigriti": (GlobalSetting.get("bh_watch_it") or "False").lower() == "true",
            "watch_yeswehack": (GlobalSetting.get("bh_watch_ywh") or "False").lower() == "true",
            "watch_vdp": (GlobalSetting.get("bh_watch_vdp") or "True").lower() == "true",
            "interval_hours": GlobalSetting.get("bh_interval") or "24",
        }
        return JsonResponse(settings)

    def post(self, request):
        from django_app.apps.controlpanel.models import GlobalSetting
        try:
            data = json.loads(request.body)
            mapping = {
                "mode": "bh_mode", "notify": "bh_notify", "discord_webhook": "bughound_discord_webhook_url",
                "telegram_token": "bh_telegram_token", "telegram_chat_id": "bh_telegram_chat_id",
                "h1_username": "bh_h1_username", "h1_token": "bh_h1_token",
                "intigriti_token": "bh_intigriti_token", "watch_hackerone": "bh_watch_h1",
                "watch_bugcrowd": "bh_watch_bc", "watch_intigriti": "bh_watch_it",
                "watch_yeswehack": "bh_watch_ywh", "interval_hours": "bh_interval",
                "watch_vdp": "bh_watch_vdp",
            }
            for key, db_key in mapping.items():
                if key in data:
                    val = data[key]
                    GlobalSetting.set(db_key, str(val).lower() if isinstance(val, bool) else str(val))

            if "interval_hours" in data:
                try:
                    interval = int(data["interval_hours"])
                    if interval < 1: interval = 24
                    from django_celery_beat.models import PeriodicTask, IntervalSchedule
                    from django.utils.timezone import now as tz_now
                    from datetime import timedelta
                    schedule, _ = IntervalSchedule.objects.get_or_create(every=interval, period=IntervalSchedule.HOURS)
                    task, _ = PeriodicTask.objects.get_or_create(
                        name="bughound-periodic-fetch",
                        defaults={
                            "interval": schedule,
                            "task": "django_app.apps.bughound.tasks.bughound_fetch.bughound_fetch",
                            "last_run_at": None,
                        },
                    )
                    task.interval = schedule
                    task.task = "django_app.apps.bughound.tasks.bughound_fetch.bughound_fetch"
                    task.save()
                except Exception:
                    pass
            return JsonResponse({"message": "Settings saved."})
        except Exception as e:
            return JsonResponse({"message": str(e)}, status=400)
