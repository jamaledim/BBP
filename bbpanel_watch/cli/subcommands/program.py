import sys, os, json
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))
from bbpanel_watch.database.selectors import get_all_programs, delete_prg, get_program_by_scope

def add_arguments(parser):
    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument('-d', '--domain', type=str, help='Returns details of passed domain\'s program.')
    group.add_argument('-dp', '--delete-program', type=str, help='Deletes passed program.')

def execute(args):
    if args.domain:
        response = get_program_by_scope(args.domain).json()
        print(json.dumps(response, indent=4))
    elif args.delete_program:
        consent = input("\nType the name of the program again in UPPERCASE: ")
        if consent and consent.isupper() and consent == args.delete_program.upper():
            result = delete_prg(args.delete_program)
            if result == 0:
                print(f"Program {args.delete_program} not found.")
                sys.exit(0)
            
            print(f"Program {args.delete_program} deleted.")  
        else:
            print(f"{args.delete_program} not deleted.")
    else:
        programs= get_all_programs()
        response = {program.program_name: program.json() for program in programs}
        print(json.dumps(response, indent=4))
