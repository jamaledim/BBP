import ipaddress

from django.core.exceptions import ValidationError

from bbpanel_watch.database.selectors import get_program_by_id

# Valid options
VALID_MODES = {"active", "passive"}
VALID_PASSIVE_PROVIDERS = {"crtsh", "subfinder", "chaos", "github", "abuseipdb", "wayback", "gau"}
VALID_ACTIVE_MODES = {"dynamic", "static"}

def validate_program_config(json_payload):
    config = {}

    program_id = json_payload.get("program_id")
    program = get_program_by_id(program_id=program_id)
    if not program_id:
        raise ValidationError("Program_id is required.")
    if not program:
        raise ValidationError("Program not found.")
        
    
    # scopes must be a list
    scopes = json_payload.get("scopes", None)
    program_dict = program.json()
    if scopes is not None:
        if not isinstance(scopes, list):
            raise ValidationError("Invalid scopes.")
        if len(scopes) == 0:
            raise ValidationError("You have to select at least one scope.")
        for scope in scopes:
            if scope not in program_dict["scopes"]:
                raise ValidationError(f"{scope} is not in {program.program_name} scopes.")
    config["scopes"] = scopes
    
    # subdomain dict
    subdomain_config = json_payload.get("subdomain", None)
    if not subdomain_config:
        raise ValidationError("No subdomains means no lives and no HTTP :D")
    if not isinstance(subdomain_config, dict):
        raise ValidationError("Invalid subdomain.")
    # modes
    modes = subdomain_config.get("modes", None)
    if not modes:
        raise ValidationError("Enumeration mode is reauired for subdomain scan.")
    if not isinstance(modes, list) or not set(modes).issubset(VALID_MODES):
        raise ValidationError("Invalid modes.")
    # passive_providers
    passive_providers = subdomain_config.get("passive_providers", None)
    if "passive" in modes and not passive_providers:
        raise ValidationError("You have to select at least one provider for passive scan.")
    if passive_providers is not None:
        if not isinstance(passive_providers, list) or not set(passive_providers).issubset(VALID_PASSIVE_PROVIDERS):
            raise ValidationError(f"passive_providers must be a list with one or more of: {', '.join(VALID_PASSIVE_PROVIDERS)}.")
    # active_types: must be a list with valid options
    active_types = subdomain_config.get("active_types", None)
    if "active" in modes and not active_types:
        raise ValidationError("You have to select at least one type of active scan.")
    if active_types is not None:
        if not isinstance(active_types, list) or not set(active_types).issubset(VALID_ACTIVE_MODES):
            raise ValidationError(f"active_modes must be a list with one or more of: {', '.join(VALID_ACTIVE_MODES)}.")
    # active resolvers
    active_resolvers = subdomain_config.get("active_resolvers", None)
    if "active" in modes and not active_resolvers:
        raise ValidationError("Provide at least one resolver for active scan.")
    if active_resolvers is not None:
        if not isinstance(active_resolvers, list) or not all(_is_valid_ip(ip) for ip in active_resolvers):
            raise ValidationError("Invalid active resolvers.")    
        
    config["subdomain"] = subdomain_config


    # lives section
    lives_config = json_payload.get("lives", None)
    http_config = json_payload.get("http", None)
    if http_config is not None and not isinstance(http_config, dict):
        raise ValidationError("Invalid http config.")
    if not lives_config and http_config:
        raise ValidationError("Live scan is required for http scan")
    if not isinstance(lives_config, dict):
        raise ValidationError("Invalid lives.")
    # live resolvers
    live_resolvers = lives_config.get("live_resolvers", None)
    if live_resolvers is not None and not live_resolvers:
        raise ValidationError("Provide at least one resolver for live scan.")
    if live_resolvers is not None:
        if not isinstance(live_resolvers, list) or not all(_is_valid_ip(ip) for ip in live_resolvers):
            raise ValidationError("Invalid live resolvers.")
    # live threads
    live_threads = lives_config.get("live_threads", None)
    if live_threads is not None and not live_threads:
        raise ValidationError("Lives scan threads is required.")
    if live_threads is not None and not (
    (isinstance(live_threads, int) and 100 <= live_threads <= 5000) or
    (isinstance(live_threads, str) and live_threads.isdigit() and 100 <= int(live_threads) <= 5000)
    ):
            raise ValidationError("Invalid live threads. live threads must be between 100 and 5000.")
    config["lives"] = lives_config

    # http section
    # http_ports: must be a list of valid port numbers (1–65535)
    http_ports = http_config.get("http_ports", None)
    if http_ports is not None and not http_ports:
        raise ValidationError("Provide at least one port for http scan.")
    if http_ports is not None:
        if not isinstance(http_ports, list) or not all(isinstance(p, int) and 1 <= p <= 65535 for p in http_ports):
            raise ValidationError("http_ports must be a list of integers between 1 and 65535.")
    # http_threads
    http_threads = http_config.get("http_threads", None)
    if http_threads is not None and not http_threads:
        raise ValidationError("Threads is required for http scan.")    
    if http_threads is not None:
        if not (
            (isinstance(http_threads, int) and 10 <= http_threads <= 500) or
            (isinstance(http_threads, str) and http_threads.isdigit() and 10 <= int(http_threads) <= 500)
        ):
            raise TypeError("Invalid http threads. http threads must be between 10 and 500.")
    # http_headers
    http_headers = http_config.get("http_headers", None)
    if http_headers is not None:
        if not isinstance(http_headers, list):
            raise ValidationError("Invalid headers")
        for header in http_headers:
            if not isinstance(header, dict) or len(header) != 1:
                raise ValidationError("Each header must be a dictionary with a single key-value pair.")
    config["http"] = http_config

    return config

def _is_valid_ip(ip):
    try:
        ipaddress.ip_address(ip)
        return True
    except ValueError:
        return False
