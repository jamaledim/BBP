# watch-cli http -dt[--detail]subdomain(incompatible with other options) -pn[--program]str, -d[--domain]str, -pv[--provider]str, -tl[--title]str, -td[--tech]str, -f[--fresh], -lt[--latest]
# -td[--tech], -lt[--latest], -tl[--title]
import os, sys, json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from bbpanel_watch.utils import add_shared_arguments

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from bbpanel_watch.database.selectors import get_http_services, get_single_http_service, get_techs

def add_arguments(parser):
    add_shared_arguments(parser)
    parser.add_argument('-td', '--tech', type=str, help='Returns all assets with passed technology.')
    parser.add_argument('-tl', '--title', type=str, help='Returns all assets with passed title.')
    parser.add_argument('-sc', '--status-code', type=str, help='Returns all assets with passed status code.')
    parser.add_argument('-lt', '--latest', action='store_true', help="Returns assets added in the last 12 hours.")
    parser.add_argument('-fu', '--fetch-urls', action='store_true', help="Returns urls of assets.")

def execute(args):
    group_args = [args.program, args.domain, args.provider, args.fresh, args.count, args.json]
    if args.detail and any(group_args):
        print("-dt is incompatible with other options.")
    elif args.detail and not any(group_args):
        http_obj = get_single_http_service(subdomain=args.detail)
        print(json.dumps(http_obj.json(), indent=4))
    elif args.tech and args.tech == 'all':
        techs = get_techs()
        response = "\n".join([f"{obj}" for obj in techs])
        print(response)
        
    else:
        http = get_http_services(
            program=args.program,
            scope=args.domain,
            provider=args.provider,
            title=args.title,
            status=args.status_code,
            tech=args.tech,
            fresh=args.fresh,
            latest=args.latest,
            count=args.count,
        )
        if not http:
            print(f"No results found with specified options. {args}")
            sys.exit(0)
        if args.count:
            print(http)
            sys.exit(0)
        elif args.fetch_urls:
            response = "\n".join([f"{obj.url}" for obj in http])
            print(response)
        elif not args.json and not args.fetch_urls:
            try:
                response = "\n".join([f"{obj.subdomain}" for obj in http])
                print(response)
            except BrokenPipeError:
                sys.exit(0)
        elif args.json:
            try:
                responses=[obj.json() for obj in http]
                for resp in responses:
                    print(json.dumps(resp))
            except BrokenPipeError:
                sys.exit(0)