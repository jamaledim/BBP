#!/usr/bin/env python3
import sys
import json
import os
import argparse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "django_app")))
import django; django.setup()

from bbpanel_watch.database.services import upsert_lives
from bbpanel_watch.database.selectors import get_subdomains, get_program_by_scope

from bbpanel_watch.tools import dnsx

from bbpanel_watch.utils import current_time, get_ip_tag


if __name__ == "__main__":
    # Get the domain from command-line arguments
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "-d", "--domain", help="Domain to resolver subdomains for", required=True
    )
    parser.add_argument(
        "-r",
        "--resolvers",
        help="Comma-separated resolvers to use. default: 8.8.4.4,129.250.35.251,208.67.222.222",
    )
    parser.add_argument(
        "-t", "--threads", help="Number of threads. default:100"
    )

    args = parser.parse_args()

    if not args.domain:
        parser.print_help()
        sys.exit()

    # Find program by scope, then get subdomains by program name
    program = get_program_by_scope(domain=args.domain)
    if not program:
        print(f"[{current_time()}] Domain '{args.domain}' does not exist in watchtower")
        sys.exit()

    obj_subs = get_subdomains(program=program.program_name)

    if obj_subs:
        print(f"[{current_time()}] Running Dnsx module for '{args.domain}'")

        # Call the dnsx function with the list of subdomains and domain name
        results = dnsx(
            subdomains_array=[obj_sub.subdomain for obj_sub in obj_subs],
            domain=args.domain,
            resolvers=args.resolvers,
            threads=args.threads,
        )

        for result in results:
            obj = json.loads(result)
            ips = obj.get("a")
            if not ips:
                continue
            tag = get_ip_tag(ips)
            upsert_lives(
                domain=args.domain,
                subdomain=obj.get("host"),
                ips=obj.get("a"),
                tag=tag,
            )
    else:
        print(f"[{current_time()}] Domain '{args.domain}' does not exist in watchtower")
