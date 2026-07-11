#!/usr/bin/env python3
import tempfile
import os

from bbpanel_watch.utils import run_command_in_bash


class Colors:
    GRAY = "\033[90m"
    RESET = "\033[0m"


def dnsx(subdomains_array, domain, resolvers:str, threads):
    resolvers = resolvers or "8.8.4.4"
    threads = threads or "100"
    # Create a temporary file to store the list of subdomains
    with tempfile.NamedTemporaryFile(delete=False, mode="w") as temp_file:
        for sub in subdomains_array:
            temp_file.write(f"{sub}\n")

    subdomains_file = temp_file.name

    # Define the command to run dnsx with specified parameters
    command = (
        f"dnsx -l {subdomains_file} -silent -resp -json "
        f"-r {resolvers} -t {threads}"
    )

    print(f"{Colors.GRAY}Executing command: {command}{Colors.RESET}")

    # Execute the command and capture the results
    results = run_command_in_bash(command)
    os.remove(subdomains_file)
    # Process the results and upsert live subdomains into the database

    return results
