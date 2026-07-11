#!/usr/bin/env python3
import sys, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.selectors import get_http_services
from bbpanel_watch.database.models import Programs
from bbpanel_watch.utils import send_discord_message, current_time
from bbpanel_watch.tools import nuclei


if __name__ == "__main__":
    domain = sys.argv[1] if len(sys.argv) > 1 else False
    program = Programs.objects(scopes=domain).first()

    if domain is False:
        print(f"Usage: watch_nuclei domain")
        sys.exit()

    https_obj = get_http_services(scope=domain)

    if https_obj:
        print(f"[{current_time()}] running Nuclei module for all HTTP services of {domain}")

        result = nuclei([http_obj.url for http_obj in https_obj])

        for obj in result:
            data = {
            "program": program.program_name,
            "url" : program.url.get("submit_url", ""),
            "icon": program.url.get("icon_url", ""),
            "asset": obj.get("host"),
            "sender": "nuclei",
            "title": "Nuclei Scan Result",
            "severity": obj.get("severity", ""),
            "impact": obj.get("impact", ""),
            "url": obj.get("matched-at"),
            "cvss-score": str(obj.get("cvss-score", "")),
            "cvss-metrics": obj.get("cvss-metrics", "")
            }
        send_discord_message(data, program.isNew)
