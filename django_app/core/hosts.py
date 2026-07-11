from django_hosts import patterns, host
from django_app.core import settings
import os, re
from dotenv import load_dotenv

load_dotenv(settings.ENV_FILE_PATH)

DOMAIN = os.getenv("DOMAIN")
BXSS_SUBDOMAIN = r'bx\.' + re.escape(DOMAIN)
HOOK_SUBDOMAIN= r'(.*)\.hook\.' + re.escape(DOMAIN)
WILDCARD = r'(?!bx|hook)(.*)' + re.escape(DOMAIN)

host_patterns = patterns('',
    host(BXSS_SUBDOMAIN, 'apps.bxss.urls', name='bxss'), # bx.domain.tld
    host(HOOK_SUBDOMAIN, 'apps.webhook.urls', name='webhook'), # *.hook.domain.tld
    host(DOMAIN, settings.ROOT_URLCONF, name='root'), # domain.tld
    host(WILDCARD, 'core.urls', name='wildcard') # *.domain.tld
)