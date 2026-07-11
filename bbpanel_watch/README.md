# watchtower
welcome to our watchtower :)

## setup the watch
1. inside the database folder run `docker compose up -d`
2. modify the config/.env file
3. install requirements
```bash
pip3 install -r requirements.txt
```
if you get error for not having virtualenv you can install them one by one with
```bash
apt install python3-xyz
```
4. configure zsh alias variables

## zshrc configurations
add following lines to your `~/.zshrc` file:
```bash
export WATCH="/opt/watch_tower"
alias watch_sync_programs="$WATCH/programs/watch_sync_programs.py"
alias watch_sync_chaos="$WATCH/chaos/watch_sync_chaos.py"
alias watch_subfinder="$WATCH/enum/watch_subfinder.py"
alias watch_crtsh="$WATCH/enum/watch_crtsh.py"
alias watch_abuseipdb="$WATCH/enum/watch_abuseipdb.py"
alias watch_chaos="$WATCH/enum/watch_chaos.py"
alias watch_wayback="$WATCH/enum/watch_wayback.py"
alias watch_gau="$WATCH/enum/watch_gau.py"
alias watch_enum_all="$WATCH/enum/watch_enum_all.py"
alias watch_fresh="$WATCH/http/watch_fresh.py"
alias watch_ns="$WATCH/ns/watch_ns.py"
alias watch_ns_static_brute="$WATCH/ns/watch_ns_static_brute.py"
alias watch_ns_dynamic_brute="$WATCH/ns/watch_ns_dynamic_brute.py"
alias watch_ns_all="$WATCH/ns/watch_ns_all.py"
alias watch_http="$WATCH/http/watch_http.py"
alias watch_http_all="$WATCH/http/watch_http_all.py"
alias watch_nuclei="$WATCH/nuclei/watch_nuclei.py"
alias watch_nuclei_all="$WATCH/nuclei/watch_nuclei_all.py"
alias watch_api="python3 $WATCH/app.py"
alias watch_cli="$WATCH/cli/cli.py"
```
5. you need to add your resolvers in ~/.resolvers

6. do the following commands for start:
```bash
watch_sync_programs
watch_sync_chaos
watch_enum_all
watch_ns_all
watch_http_all
watch_nuclei_all
```
7. run with this command:
```bash
python3 app.py
```
8. put watch.sh in cronjob


## TODO

- [x] CLI
- [x] don't notify newly added program's changes on first run
- [ ] portscan via naabu
- [ ] ssl search and portscan on cidr
- [x] Nuclei result notification
- [ ] Develope Pegex
- [x] create watch_fresh module to watch on new http and subdomain services
- [ ] develope watch_programs module to notify hackerone, bugcrowd, intigriti and yeswehack program changes
- [x] improve http changes notifications so it sends only one notification (currently it sends multiple notification if a host status code changes from 404 to 200.)

## Bug Fixes
- httpx module was using `-ports 443` whcih resulted in error `400 The plain HTTP request was sent to HTTPS port` because httpx doesn't force https if a ssl error exist in host and can be fixed using `-ports https:443`

## Features Added
- watch_fresh module added to watch fresh assets (added in the last 24 hours) for changes. It enables the user to add a cron job to explicitly watch fresh assets only.
- watch_cli module added to fetch results from database in command-line interface.([documentation](/cli/README.md))
- Http database model is now storing a new value named response_hash which is a dictionary containing header_sha1 and body_sha1 that can be used to determine changes in http response.