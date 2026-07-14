#!/usr/bin/env python3
import sys, re, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.services import upsert_subdomain
from bbpanel_watch.database.selectors import get_program_by_scope
from bbpanel_watch.tools.chaos import chaos as chaos_tool
from bbpanel_watch.utils import current_time


if __name__ == "__main__":
    domain = sys.argv[1] if len(sys.argv) > 1 else False

    if not domain:
        print(f"Usage: watch_chaos domain [token]")
        sys.exit()

    program = get_program_by_scope(domain)

    if program:
        print(f"[{current_time()}] running Chaos module for '{domain}'")
        token = sys.argv[2] if len(sys.argv) > 2 else os.getenv("CHAOS_TOKEN", "")
        subs = chaos_tool(domain, token)
        for sub in subs:
            if (
                re.search(r"\.\s*" + re.escape(domain), sub, re.IGNORECASE)
                and "*" not in sub
            ):
                upsert_subdomain(program.program_name, sub, "chaos", from_domain=domain)
    else:
        print(f"[{current_time()}] scope for '{domain}' does not exist in watchtower")
