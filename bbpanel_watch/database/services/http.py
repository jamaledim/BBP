from bbpanel_watch.database.models import Programs, Http
from bbpanel_watch.utils import current_time, send_discord_message, get_domain_name, is_in_scope
from datetime import datetime


def upsert_http(subdomain, scope, ips, tech, title, status_code, headers, url, final_url, favicon, response_hash):
    # {"timestamp":"2024-09-22T12:44:44.856718239+03:00","hash":{"body_sha1":"832e403d42aac1fec93e4f602338544d3fd2e4f1","header_sha1":"c00b7b44bcebe0b261b753db819dafd708875bb9"},"port":"443","url":"https://ca.email.epicgames.com:443/","input":"https://ca.email.epicgames.com/","title":"403 Forbidden","scheme":"https","webserver":"Apache","content_type":"text/html","method":"GET","host":"96.47.24.156","path":"/","header":{"content_length":"199","content_type":"text/html; charset=iso-8859-1","date":"Sun, 22 Sep 2024 09:44:44 GMT","server":"Apache","strict_transport_security":"max-age=86400"},"time":"20.454519757s","a":["96.47.24.156","95.100.173.64","193.108.91.23","193.108.91.200","23.211.61.64","23.61.199.64","184.85.248.65","23.74.25.64","2.22.230.64"],"aaaa":["2600:1401:2::17","2600:1401:2::c8"],"cname":["email.epicgames.com.ca.maas.zetaglobal.net","zapps-gtm.e-dialog.com","zapps.zetaglobal.net.akadns.net","zapps-vip.bo3.e-dialog.com"],"tech":["Apache HTTP Server","HSTS"],"words":14,"lines":7,"status_code":403,"content_length":199,"failed":false,"knowledgebase":{"PageType":"error","pHash":0},"resolvers":["80.209.228.143:53","1.1.1.1:53"]}

    program = Programs.objects(scopes=scope).first()
    if not is_in_scope(subdomain, [scope], program.ooscopes):
        return True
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
        data['change'] = []
        changed_fields = []
        meaningful_change = False

        if existing.title != title:
            data["change"].append(f"- From title `{existing.title}` To title `{title if title else None}`")
            changed_fields.append("title")
            meaningful_change = True
            existing.title = title

        if existing.status_code != status_code:
            data['change'].append(f"- From status code `{existing.status_code}` To status code `{status_code}`")
            changed_fields.append("status_code")
            meaningful_change = True
            existing.status_code = status_code

        if existing.favicon != favicon:
            data['change'].append(f"- From favhash `{existing.favicon}` To favhash `{favicon if favicon else None}`")
            changed_fields.append("favhash")
            existing.favicon = favicon

        old_hash = existing.response_hash.get('body_sha1') if existing.response_hash else None
        new_hash = response_hash.get('body_sha1') if response_hash else None
        if old_hash != new_hash:
            data['change'].append(f"- body_sha1 `{old_hash}` → `{new_hash}`")
            changed_fields.append("bodyhash")
            existing.response_hash = response_hash

        old_ips = set(existing.ips or [])
        new_ips = set(ips or [])
        if old_ips != new_ips:
            added = new_ips - old_ips
            removed = old_ips - new_ips
            parts = []
            if added:
                parts.append(f"+{', '.join(added)}")
            if removed:
                parts.append(f"-{', '.join(removed)}")
            data['change'].append(f"- IPs: {'; '.join(parts)}")
            changed_fields.append("ips")
            existing.ips = ips

        old_tech = set(existing.tech or [])
        new_tech = set(tech or [])
        if old_tech != new_tech:
            added = new_tech - old_tech
            removed = old_tech - new_tech
            parts = []
            if added:
                parts.append(f"+{', '.join(added)}")
            if removed:
                parts.append(f"-{', '.join(removed)}")
            data['change'].append(f"- Tech: {'; '.join(parts)}")
            changed_fields.append("tech")
            meaningful_change = True
            existing.tech = tech

        old_headers = set(existing.headers.keys()) if existing.headers else set()
        new_headers = set(headers.keys()) if headers else set()
        if old_headers != new_headers:
            added_hdrs = new_headers - old_headers
            removed_hdrs = old_headers - new_headers
            parts = []
            if added_hdrs:
                for h in added_hdrs:
                    parts.append(f"+`{h}: {headers[h]}`")
            if removed_hdrs:
                for h in removed_hdrs:
                    parts.append(f"-`{h}`")
            data['change'].append(f"- Headers: {'; '.join(parts)}")
            changed_fields.append("headers")
            meaningful_change = True
            existing.headers = headers

        existing.scope = get_domain_name(subdomain)
        existing.ips = ips
        existing.tech = tech
        existing.headers = headers
        existing.url = url
        existing.response_hash = response_hash
        existing.final_url = final_url
        existing.last_update = datetime.now()
        existing.save()

        if changed_fields and meaningful_change:
            print(f"[{current_time()}] Updated subdomain: {subdomain} ({', '.join(changed_fields)})")
            final_change = "\n".join(data['change'])
            data['change'] = final_change
            send_discord_message(data)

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