import httpx
from typing import Optional, Dict, Any, Union

class HTTPClient:
    def __init__(self, timeout: int = 10, headers: Optional[Dict[str, str]] = None):
        self.timeout = timeout
        self.headers = headers or {
            "User-Agent": "BBPanel-Bakcend HTTP Client/1.0"
        }

    def request(
        self,
        method: str,
        url: str,
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Union[Dict[str, Any], str]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Optional[httpx.Response]:
        try:
            response = httpx.request(
                method=method.upper(),
                url=url,
                params=params,
                data=data,
                json=json,
                headers={**self.headers, **(headers or {})},
                timeout=self.timeout,
                follow_redirects=True
            )
            # response.raise_for_status()
            return response
        except httpx.HTTPStatusError as e:
            print(f"[!] HTTP error {e.response.status_code} for {url}: {e}")
        except httpx.RequestError as e:
            print(f"[!] Request failed for {url}: {e}")
        except Exception as e:
            print(f"[!] Unexpected error for {url}: {e}")
        return None