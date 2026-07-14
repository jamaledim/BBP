from bbpanel_watch.utils import run_command_in_bash
import tempfile, os, json, subprocess, sys


def httpx(subdomains, domain, threads, headers, ports):
    ports = ports.replace("80,","http:80,").replace("443,","https:443,") if ports else "https:443,http:80"
    threads = threads or "10"
    headers = headers or []

    with tempfile.NamedTemporaryFile(delete=False, mode="w") as temp_file:
        for sub in subdomains:
            temp_file.write(f"{sub}\n")

    subdomains_file = temp_file.name
    total = len(subdomains)
    print(f"[*] probing {total} subdomain(s) with httpx_go ({threads} threads)")

    command = f"httpx_go -l {subdomains_file} -silent -json -t '{threads}' -favicon -fhr -tech-detect -irh -include-chain -ports '{ports}' -extract-fqdn -H 'User-Agent: Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:108.0) Gecko/20100101 Firefox/108.0' -H 'Referer: https://{domain}' -hash sha1 -retries 3"

    for header in headers:
        headerkv = header.split(":")
        command += f" -H {headerkv[0]}: {headerkv[1]}"

    responses = []
    count = 0
    try:
        proc = subprocess.Popen(
            ["bash", "-c", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                response = json.loads(line)
                responses.append(response)
                count += 1
                if count % 50 == 0:
                    print(f"[*] probed {count}/{total} ({int(count/total*100)}%)")
            except json.JSONDecodeError:
                pass
        proc.wait()
    except Exception as e:
        print(f"[!] httpx_go error: {e}", file=sys.stderr)

    print(f"[*] httpx_go finished: {count} responded")
    os.remove(subdomains_file)
    return responses
