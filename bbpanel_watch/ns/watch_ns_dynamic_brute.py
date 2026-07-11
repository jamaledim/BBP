#!/usr/bin/env python3
import sys, re, os
import argparse

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.services import upsert_subdomain, upsert_lives
from bbpanel_watch.database.selectors import get_program_by_scope

from bbpanel_watch.tools import dynamic_brute

from bbpanel_watch.utils import current_time


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-d", "--domain", help="Domain to scan subdomains for")
    parser.add_argument("-r", "--resolvers", help="Resolvers to use ")
    
    args = parser.parse_args()
    domain = args.domain

    if not domain:
        parser.print_help()
        sys.exit()

    program = get_program_by_scope(domain)

    if program:
        print(f"[{current_time()}] running ns_brute module for '{domain}'")
        subs = dynamic_brute(domain, args.resolvers)
        for sub in (subs or []):
            if re.search(r"\.\s*" + re.escape(domain), sub, re.IGNORECASE):
                upsert_subdomain(program.program_name, sub, "dynamic_brute", from_domain=domain)
                upsert_lives(domain=domain, subdomain=sub, ips=[], tag="", source="dynamic_brute")
    else:
        print(f"[{current_time()}] scope for '{domain}' does not exist in watchtower")
