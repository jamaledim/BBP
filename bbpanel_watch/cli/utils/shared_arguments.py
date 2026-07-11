def add_shared_arguments(parser):
    parser.add_argument('-dt', '--detail', type=str, help='Returns details of passed asset. (incompatible with other options)')
    parser.add_argument('-pn', '--program', type=str, help="Returns all assets for passed program.")
    parser.add_argument('-d', '--domain', type=str, help="Returns all assets for passed domain.")
    parser.add_argument('-pv', '--provider', type=str, help="Returns all assets found by passed provider.")
    parser.add_argument('-f', '--fresh', action='store_true', help="Returns assets added in the last 24 hours.")
    parser.add_argument('-c', '--count', action="store_true", help="Returns count of assets.")
    parser.add_argument("-j", "--json", action='store_true', help="Returns json lines output if provided.")