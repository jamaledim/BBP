from bbpanel_watch.utils import run_command_in_bash

import tempfile
import os


class Colors:
    GRAY = "\033[90m"
    RESET = "\033[0m"


def githubscan(domain, tokens):
    # Create a temporary file to store the result
    temp_file = tempfile.NamedTemporaryFile()
        
    command = f'github-subdomains -d {domain} -raw -t "{tokens}" -k -o {temp_file.name}'
    print(f"{Colors.GRAY}Executing commands: {command}{Colors.RESET}")
    res = run_command_in_bash(command)
    res_num = len(res) if res else 0
    
    os.remove(temp_file)
    print(f"{Colors.GRAY}done for {domain}, results: {res_num}{Colors.RESET}")
    
    return res




