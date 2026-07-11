from bbpanel_watch.utils import run_command_in_bash
from bbpanel_watch.config import config
import tempfile, os, json


class Colors:
    GRAY = "\033[90m"
    RESET = "\033[0m"


def nuclei(urls):

    with tempfile.NamedTemporaryFile(delete=False, mode="w") as temp_file:
        for url in urls:
            temp_file.write(f"{url}\n")

    urls_file = temp_file.name
    WATCH_DIR = config().get("WATCH_DIR")
    command = f"nuclei -l {urls_file} -config {WATCH_DIR}nuclei/public-config.yaml -j -silent"

    print(f"{Colors.GRAY}Executing commands: {command}{Colors.RESET}")

    result = run_command_in_bash(command, read_line=False)

    responses = []
    for r in result.splitlines():
        response = json.loads(r)
        responses.append(response)
    os.remove(urls_file)
    return responses
