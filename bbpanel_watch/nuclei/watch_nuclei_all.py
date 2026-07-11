#!/usr/bin/env python3
import sys, os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bbpanel_watch.database.selectors import get_http_services
from bbpanel_watch.utils import send_discord_message, current_time
from bbpanel_watch.tools import nuclei


if __name__ == "__main__":

    https_obj = get_http_services()

    if https_obj:
        print(f"[{current_time()}] running Nuclei module for all HTTP services")

        results = nuclei([http_obj.url for http_obj in https_obj])

        if results != "":
            send_discord_message(results)
