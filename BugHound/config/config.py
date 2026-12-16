import os

def config():

    return {
        "MODE": os.getenv("MODE", 'api'),
        "LOG_LEVEL": os.getenv("LOG_LEVEL", 'INFO'),
        "WATCH_VDP": os.getenv("WATCH_VDP", "True"),
        "NOTIFY": os.getenv("NOTIFY", "False"),
        "TELEGRAM_TOKEN": os.getenv("TELEGRAM_TOKEN") or "",
        'TELEGRAM_CHAT_ID': os.getenv("TELEGRAM_CHAT_ID") or "",
        "DISCORD_WEBHOOK": os.getenv("DISCORD_WEBHOOK") or "",
        "DB_NAME": os.getenv("DB_NAME", 'bbpanel-watch'),
        "DB_HOST": os.getenv("DB_HOST", 'watch-mongo'),
        "DB_PORT": int(os.getenv("DB_PORT", 27017)),
        "DB_USERNAME": os.getenv("DB_USERNAME") or "",
        "DB_PASSWORD": os.getenv("DB_PASSWORD") or "",
        "WATCH_HACKERONE": os.getenv("WATCH_HACKERONE", "True"),
        "HACKERONE_USERNAME": os.getenv("HACKERONE_USERNAME") or "",
        "HACKERONE_TOKEN": os.getenv("HACKERONE_TOKEN") or "",
        "WATCH_BUGCROWD": os.getenv("WATCH_BUGCROWD", "True"),
        "WATCH_INTIGRITI": os.getenv("WATCH_INTIGRITI", "False"),
        "INTIGRITI_TOKEN": os.getenv("INTIGRITI_TOKEN") or "",
        "WATCH_YESWEHACK": os.getenv("WATCH_YESWEHACK", "False"),
    }

import logging
import httpx
import json
import time
from tenacity import (retry, stop_after_attempt, wait_random_exponential, before_log,
                      retry_if_exception, after_log)

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _is_transient_error(exc: BaseException) -> bool:
    """Return True only for errors that may succeed if the request is repeated.

    Connection errors, malformed JSON, rate limiting (429) and server errors
    (5xx) are transient. Client errors such as 400 are permanent, so retrying
    them only stalls the crawl before failing with the same error.
    """
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        return status == 429 or status >= 500
    return isinstance(exc, (httpx.RequestError, json.JSONDecodeError))

class API:
    def __init__(self, base_url: str, rate_limit: float = 0.5) -> None:
        self.base_url = base_url
        self.session = httpx.Client()
        self.logger = logging.getLogger(self.__class__.__name__)
        self.rate_limit = rate_limit

    def _wait(self):
        time.sleep(self.rate_limit)

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_random_exponential(multiplier=1, max=60, min=30),
        retry=retry_if_exception(_is_transient_error),
        reraise=True,
        after=after_log(logger, logging.WARNING)
    )
    def get(self, endpoint: str, params: dict = None) -> dict:
        """
        Send an HTTP GET request to the specified API endpoint and return the response as a dictionary.

        Args:
            endpoint (str): The API endpoint to request.
            params (dict): Query parameters to include in the request.

        Returns:
            dict: A dictionary representing the response JSON.
        """
        try:
            response = self.session.get(endpoint, params=params, timeout=60.0)
            response.raise_for_status()
            self._wait()
            return response.json()
        except httpx.HTTPError as e:
            if hasattr(e, 'response') and e.response.status_code == 403:
                return e.response.json()
            if hasattr(e, 'response') and e.response.status_code == 404:
                return e.response.json()
            else:
                self.logger.error(f"Error: {e}, Endpoint: {endpoint}")
                raise
        except json.JSONDecodeError as e:
            self.logger.error(
                f"Error decoding response JSON: {e}, Endpoint: {endpoint}")
            raise
        except Exception as e:
            # Ignore any error raised after all retry attempts
            self.logger.warning(f"Ignoring error after all attempts: {e}")
            return {}
