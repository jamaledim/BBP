#!/usr/bin/env python3

from subcommands import http, subdomain, live, program
import argparse
from formatter import CustomHelpFormatter

def create_parser():
    parser = argparse.ArgumentParser(
        description="Watch Tower CLI",
        formatter_class=CustomHelpFormatter
    )

    subparsers = parser.add_subparsers(dest="subcommand")

    # watch_cli live
    subparsers.add_parser('live', help='watch-cli live')

    # watch-cli subdomain
    subparsers.add_parser('subdomain', help='watch-cli subdomain')  

    # watch-cli http
    subparsers.add_parser('http', help='watch-cli http')

    # watch-cli program
    subparsers.add_parser('program', help="watch-cli program")

    return parser

def main():
    parser = argparse.ArgumentParser(
        description="Watch Tower CLI 🛕",
        formatter_class=CustomHelpFormatter
        )

    subparsers = parser.add_subparsers(dest="subcommand")

    # watch-cli live
    live_parser = subparsers.add_parser('live', help='watch-cli live')
    live.add_arguments(live_parser)

    # watch-cli subdomain
    subdomain_parser = subparsers.add_parser('subdomain', help='watch-cli subdomain')
    subdomain.add_shared_arguments(subdomain_parser)

    # watch-cli http
    http_parser = subparsers.add_parser('http', help='watch-cli http')
    http.add_arguments(http_parser)

    # watch-cli program
    program_parser = subparsers.add_parser('program', help="watch-cli program")
    program.add_arguments(program_parser)

    args = parser.parse_args()
    parser = create_parser()

    if args.subcommand == 'live':
        live.execute(args)
    elif args.subcommand == 'subdomain':
        subdomain.execute(args)
    elif args.subcommand == 'http':
        http.execute(args)
    elif args.subcommand == 'program':
        program.execute(args)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()

