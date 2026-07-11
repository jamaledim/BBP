import json
from django_app.core.settings import BASE_DIR
import os

tasks_config_file = BASE_DIR / "apps" / "controlpanel" / "tasks" / "default_program_config.json"

def config(tasks_config_file_path=tasks_config_file):
    
    with open(tasks_config_file_path) as f:
        config = json.load(f)

        def _get_setting(key, env_key=None):
            try:
                from django_app.apps.controlpanel.models import GlobalSetting
                val = GlobalSetting.get(key)
                if val:
                    return val
            except Exception:
                pass
            return os.getenv(env_key, "") if env_key else ""

        gh_tokens = _get_setting("github_tokens", "GITHUB_TOKENS")
        chaos_token = _get_setting("chaos_token")

        config["subdomain_enumeration"]["passive"]["tokens"]["github"] = gh_tokens.split(",") if gh_tokens else []
        config["subdomain_enumeration"]["passive"]["tokens"]["chaos"] = chaos_token if chaos_token else ""
        
        return config
