import os, sys, json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../")))
from bbpanel_watch.utils import add_shared_arguments

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

from bbpanel_watch.database.selectors import get_subdomains, get_single_subdomain

def add_argumets(parser):
    add_shared_arguments(parser)

def execute(args):
    group_args = [args.program, args.domain, args.provider, args.fresh, args.count, args.json]
    if args.detail and any(group_args):
        print("-dt is incompatible with other opt   ions.")
    elif args.detail and not any(group_args):
        subdomain_obj = get_single_subdomain(subdomain=args.detail)
        print(json.dumps(subdomain_obj.json(), indent=4))
    else:
        subdomains = get_subdomains(
            program=args.program, 
            scope=args.domain,
            provider=args.provider,
            fresh=args.fresh,
            count=args.count,
        )
        if not subdomains:
            print(f"No results found with specified options. {args}")
            sys.exit(0)
        if args.count:
            print(subdomains)
            sys.exit(0)
        elif not args.json:
            try:
                response = "\n".join([f"{obj.subdomain}" for obj in subdomains])
                print(response)
            except BrokenPipeError:
                sys.exit(0)
        elif args.json:
            try:
                responses=[obj.json() for obj in subdomains]
                for resp in responses:
                    print(json.dumps(resp))
            except BrokenPipeError:
                sys.exit(0)