#!/usr/bin/env python3
import sys, re, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.services import upsert_subdomain
from bbpanel_watch.database.selectors import get_program_by_scope

from bbpanel_watch.tools import subfinder

from bbpanel_watch.utils import current_time


if __name__ == "__main__":
    domain = sys.argv[1] if len(sys.argv) > 1 else False

    if not domain:
        print(f"Usage: watch_subfinder domain")
        sys.exit()

    program = get_program_by_scope(domain)

    if program:
        print(f"[{current_time()}] running Subfinder module for '{domain}'")
        provider_config = os.getenv("SUBFINDER_PROVIDER_CONFIG", "")
        provider_config_path = None
        if provider_config:
            import tempfile
            tmp = tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False)
            tmp.write(provider_config)
            tmp.close()
            provider_config_path = tmp.name
            print(f"[{current_time()}] using provider config: {provider_config_path}")
        try:
            subs = subfinder(domain, provider_config=provider_config_path)
        finally:
            if provider_config_path and os.path.exists(provider_config_path):
                os.unlink(provider_config_path)
                print(f"[{current_time()}] cleaned up provider config: {provider_config_path}")
        for sub in subs:
            if re.search(r"\.\s*" + re.escape(domain), sub, re.IGNORECASE):
                upsert_subdomain(program.program_name, sub, "subfinder", from_domain=domain)
    else:
        print(f"[{current_time()}] scope for '{domain}' does not exist in watchtower")
