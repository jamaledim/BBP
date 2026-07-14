from bbpanel_watch.utils import run_command_in_bash


class Colors:
    GRAY = "\033[90m"
    RESET = "\033[0m"


def subfinder(domain, provider_config=None):
    command = f"subfinder -d {domain} -all"
    if provider_config:
        command += f" -pc {provider_config}"
    print(f"{Colors.GRAY}Executing commands: {command}{Colors.RESET}")
    res = run_command_in_bash(command)
    res_num = len(res) if res else 0
    print(f"{Colors.GRAY}done for {domain}, results: {res_num}{Colors.RESET}")
    return res
