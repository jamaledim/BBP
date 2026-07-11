from bbpanel_watch.database.models import Programs, Http
from bbpanel_watch.utils import current_time, send_discord_message, get_domain_name
from datetime import datetime


def upsert_http(subdomain, scope, ips, tech, title, status_code, headers, url, final_url, favicon, response_hash):
    # {"timestamp":"2024-09-22T12:44:44.856718239+03:00","hash":{"body_sha1":"832e403d42aac1fec93e4f602338544d3fd2e4f1","header_sha1":"c00b7b44bcebe0b261b753db819dafd708875bb9"},"port":"443","url":"https://ca.email.epicgames.com:443/","input":"https://ca.email.epicgames.com/","title":"403 Forbidden","scheme":"https","webserver":"Apache","content_type":"text/html","method":"GET","host":"96.47.24.156","path":"/","header":{"content_length":"199","content_type":"text/html; charset=iso-8859-1","date":"Sun, 22 Sep 2024 09:44:44 GMT","server":"Apache","strict_transport_security":"max-age=86400"},"time":"20.454519757s","a":["96.47.24.156","95.100.173.64","193.108.91.23","193.108.91.200","23.211.61.64","23.61.199.64","184.85.248.65","23.74.25.64","2.22.230.64"],"aaaa":["2600:1401:2::17","2600:1401:2::c8"],"cname":["email.epicgames.com.ca.maas.zetaglobal.net","zapps-gtm.e-dialog.com","zapps.zetaglobal.net.akadns.net","zapps-vip.bo3.e-dialog.com"],"tech":["Apache HTTP Server","HSTS"],"words":14,"lines":7,"status_code":403,"content_length":199,"failed":false,"knowledgebase":{"PageType":"error","pHash":0},"resolvers":["80.209.228.143:53","1.1.1.1:53"]}

    program = Programs.objects(scopes=scope).first()
    # program.program_name

    data = {
        "program": program.program_name,
        "url": program.url.get("submit_url", ""),
        "icon": program.url.get("icon_url", ""),
        "asset": url,
        "sender": "http",
        "title": "New HTTP Service"
    }

    # already existed http service
    existing = Http.objects(subdomain=subdomain).first()
    if existing:

        data['title'] = "Change in HTTP service"
        data ['change'] = []

        if existing.title != title:
            data["change"].append(f"- From title `{existing.title}` To title `{title if title else None}`")
            print(f"[{current_time()}] changes title for subdomain: {subdomain}")
            existing.title = title
        elif existing.status_code != status_code:
            data['change'].append(f"- From status code `{existing.status_code}` To status code `{status_code}`")
            print(f"[{current_time()}] changes status code for subdmoain: {subdomain}")
            existing.status_code = status_code
        elif existing.favicon != favicon:
            data['change'].append(f"- From favhash `{existing.favicon}` To favhash `{favicon if favicon else None}`")
            print(f"[{current_time()}] changes favhash for subdomain: {subdomain}")
            existing.favicon = favicon
        elif existing.response_hash.get('body_sha1') != response_hash.get('body_sha1'):
            data['change'].append(f"- From `{existing.response_hash.get('body_sha1')}` to `{response_hash.get('body_sha1')}`")
            print(f"[{current_time()}] changes bodyhash for subdomain: {subdomain}")
            existing.response_hash = response_hash
        for header in existing.headers:
            if header not in headers:
                data['change'].append(f"- New Header added `{header}`")

        final_change = ""
        for change in data['change']:
            final_change += f'{change}\n'
        
        if final_change:
            data['change'] = final_change
            send_discord_message(data)

        existing.scope = get_domain_name(subdomain)
        existing.ips = ips
        existing.tech = tech
        existing.headers = headers
        existing.url = url
        existing.response_hash = response_hash
        existing.final_url = final_url
        existing.last_update = datetime.now()
        existing.save()

    else:
        new_http = Http(
            program_name = program.program_name,
            subdomain = subdomain,
            scope = get_domain_name(subdomain),
            ips = ips,
            tech = tech,
            title = title,
            status_code = status_code,
            headers = headers,
            url = url,
            final_url = final_url,
            favicon = favicon,
            created_date = datetime.now(),
            last_update = datetime.now()
        )
        new_http.save()

        send_discord_message(data, program.isNew)
        print(f"[{current_time()}] Inserted new http service: {subdomain}")

    return True