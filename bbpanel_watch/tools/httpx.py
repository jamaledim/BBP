from bbpanel_watch.utils import run_command_in_bash
import tempfile, os, json


class Colors:
    GRAY = "\033[90m"
    RESET = "\033[0m"


def httpx(subdomains, domain, threads, headers, ports):
    ports = ports.replace("80,","http:80,").replace("443,","https:443,") if ports else "https:443,http:80"
    threads = threads or "10"
    headers = headers or []

    with tempfile.NamedTemporaryFile(delete=False, mode="w") as temp_file:
        for sub in subdomains:
            temp_file.write(f"{sub}\n")

    subdomains_file = temp_file.name

    command = f"httpx_go -l {subdomains_file} -silent -json -t '{threads}' -favicon -fhr -tech-detect -irh -include-chain -ports '{ports}' -extract-fqdn -H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:108.0) Gecko/20100101 Firefox/108.0' -H 'Referer: https://{domain}' -hash sha1 -retries 3"
    
    for header in headers:
        headerkv = header.split(":")
        command += f"-H {headerkv[0]}: {headerkv[1]}"

    print(f"{Colors.GRAY}Executing commands: {command}{Colors.RESET}")

    result = run_command_in_bash(command, read_line=False)
    
    if result:
        responses = []
        for r in result.splitlines():
            response = json.loads(r)
            responses.append(response)
        os.remove(subdomains_file)
        return responses
