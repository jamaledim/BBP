#!/usr/bin/env python3
import sys, os

# sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.selectors import get_lives, get_http_services
from bbpanel_watch.database.services import upsert_http
from bbpanel_watch.utils import  get_domain_name, current_time
from bbpanel_watch.tools import httpx


if __name__ == "__main__":

    obj_lives = get_lives(fresh=True)
    obj_http = get_http_services(fresh=True)

    fresh_assets = []

    if obj_lives:
        fresh_subdomains = [obj.subdomain for obj in obj_lives]
        for subdomain in fresh_subdomains:
            fresh_assets.append(subdomain)
        
    if obj_http:
        fresh_http = [http_obj.subdomain for http_obj in obj_http]
        for service in fresh_http:
            fresh_assets.append(service)

    if fresh_assets:
        print(f"[{current_time()}] running HTTP service discovery on fresh assets...")
        result = httpx(fresh_assets, 'www.google.com')
        if result:
            for obj in result:
                http = {
                    "subdomain": obj.get("input"),
                    "scope": get_domain_name(obj.get("input")),
                    "ips": obj.get("a", ""),
                    "tech": obj.get("tech", []),
                    "title": obj.get("title", ""),
                    "status_code": str(obj.get("status_code", "")),
                    "headers": obj.get("header", {}),
                    "url": obj.get("url", ""),
                    "final_url": obj.get("final_url", ""),
                    "favicon": obj.get("favicon", ""),
                    "response_hash" : obj.get("hash")
                }
                upsert_http(**http)
