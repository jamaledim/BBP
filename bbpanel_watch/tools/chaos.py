import os

from bbpanel_watch.utils import run_command_in_bash, current_time


def chaos(domain, token=None):
    """
    Enumerate subdomains for `domain` using the ProjectDiscovery Chaos CLI.

    The token is passed through the CHAOS_TOKEN environment variable (expanded
    by the shell at runtime) so it is never written into the command string,
    process arguments, or job logs.
    """
    if not token:
        token = os.getenv("CHAOS_TOKEN", "")
    if not token:
        print(f"[{current_time()}] Chaos token not configured; skipping Chaos module for '{domain}'")
        return []

    os.environ["CHAOS_TOKEN"] = token
    command = 'chaos -silent -key "$CHAOS_TOKEN" -d ' + domain
    res = run_command_in_bash(command)
    if res is False:
        return []
    return res
