#!/usr/bin/env python3
import os, sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.selectors import get_all_programs

from bbpanel_watch.config import config
from bbpanel_watch.utils import current_time, run_command_in_bash


if __name__ == "__main__":
    programs = get_all_programs()

    for program in programs:
        for domain in program.scopes:
            print(f"[{current_time()}] name resolution for '{domain}' domain...")

            ns_path = config().get("WATCH_DIR") + "ns"
            run_command_in_bash(f"python3 {ns_path}/watch_ns.py -d {domain} -r ${",".join(program.config['lives']['live_resolvers'])} -t {program.config['lives']['live_threads']}")
            # run_command_in_bash(f"python3 {ns_path}/watch_ns_brute.py {domain}")
