#!/usr/bin/env python3
import sys, os, gc
import argparse
import ipaddress

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "django_app")))
import django; django.setup()

from bbpanel_watch.database.selectors import get_lives, get_program_by_scope
from bbpanel_watch.database.services import upsert_http
from bbpanel_watch.utils import current_time, is_in_scope
from bbpanel_watch.tools import httpx


def _has_public_ip(ips):
    if not ips:
        return False
    try:
        return any(not ipaddress.ip_address(ip).is_private for ip in ips)
    except ValueError:
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--domain", help="Domain to scan subdomains for")
    parser.add_argument("-t", "--threads", help="Resolvers to use.")
    parser.add_argument("-H", "--header", help="Http headers to use. -H 'headerkey:headervalue'", action="append")
    parser.add_argument("-p", "--ports", help="Comma separated ports to use")
    
    args = parser.parse_args()
    domain = args.domain

    obj_lives = get_lives(scope=domain)

    if obj_lives:
        program = get_program_by_scope(domain)
        ooscopes = program.ooscopes if program else []
        in_scope_lives = [obj for obj in obj_lives if is_in_scope(obj.subdomain, [domain], ooscopes)]
        oos_filtered = len(obj_lives) - len(in_scope_lives)
        if oos_filtered:
            print(f"[{current_time()}] skipped {oos_filtered} host(s) matching out-of-scope patterns")
        public_lives = [obj for obj in in_scope_lives if _has_public_ip(obj.ips)]
        skipped = len(obj_lives) - len(public_lives)
        if skipped:
            print(f"[{current_time()}] skipped {skipped} host(s) with internal IPs")

        if public_lives:
            total = len(public_lives)
            print(f"[{current_time()}] running HTTPx module for '{domain}' ({total} subdomains)")

            chunk_size = 500
            chunks = [public_lives[i:i + chunk_size] for i in range(0, total, chunk_size)]
            num_chunks = len(chunks)

            updated = 0
            total_probed = 0
            for idx, chunk in enumerate(chunks, 1):
                subdomains = [obj.subdomain for obj in chunk]
                print(f"[{current_time()}] chunk {idx}/{num_chunks} — probing {len(subdomains)} host(s)")
                result = httpx(subdomains, domain, threads=args.threads, headers=args.header, ports=args.ports)
                chunk_probed = len(result)
                total_probed += chunk_probed
                for obj in result:
                    http = {
                        "subdomain": obj.get("input"),
                        "scope": domain,
                        "ips": obj.get("a", ""),
                        "tech": obj.get("tech", []),
                        "title": obj.get("title", ""),
                        "status_code": str(obj.get("status_code", "")),
                        "headers": obj.get("header", {}),
                        "url": obj.get("url", ""),
                        "final_url": obj.get("final_url", ""),
                        "favicon": obj.get("favicon", ""),
                        "response_hash": obj.get("hash")
                    }
                    r = upsert_http(**http)
                    if r:
                        updated += 1
                print(f"[{current_time()}] chunk {idx}/{num_chunks} complete: {chunk_probed} probed, running total: {total_probed} probed / {updated} changed")
                del result
                gc.collect()

            print(f"[{current_time()}] scan complete for '{domain}': {total_probed} probed, {updated} changed")
