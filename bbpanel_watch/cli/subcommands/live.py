# watch-cli live -dt[--detail]subdomain(incompatible with other options) -pn[--program]str -d[--domain]str, -pv[--provider]str, -tg[--tag]public,private, -c[--count]int, -l[--limit]int, -j[--json]
import os, sys, json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from bbpanel_watch.utils.shared_arguments import add_shared_arguments

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from bbpanel_watch.database.selectors import get_lives, get_single_live

def add_arguments(parser):
    add_shared_arguments(parser)
    parser.add_argument("-tg", "--tag", type=str, help="Returns live assets with passed ip tag [public, private, cdn].")

def execute(args):
    group_args = [args.program, args.domain, args.provider, args.fresh, args.count, args.json]
    if args.detail and any(group_args):
        print("-dt is incompatible with other options.")
    elif args.detail and not any(group_args):
        live_subdomain_obj = get_single_live(subdomain=args.detail)
        if live_subdomain_obj:
            print(json.dumps(live_subdomain_obj.json(), indent=4))
        else:
            print(f"{args.detail} not found")
    else:
        live_subdomains = get_lives(
            program=args.program, 
            scope=args.domain,
            provider=args.provider,
            fresh=args.fresh,
            count=args.count,
            tag= args.tag
        )
        if not live_subdomains:
            print(f"No results found with specified options.")
            sys.exit(0)
        if args.count:
            print(live_subdomains)
            sys.exit(0)
        elif not args.json:
            try:
                response = "\n".join([f"{obj.subdomain}" for obj in live_subdomains])
                print(response)
            except BrokenPipeError:
                sys.exit(0)
        elif args.json:
            try:
                responses=[obj.json() for obj in live_subdomains]
                for resp in responses:
                    print(json.dumps(resp))
            except BrokenPipeError:
                sys.exit(0)