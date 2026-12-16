from config import API
from typing import List
import httpx


def _is_pagination_cap_error(error: httpx.HTTPStatusError) -> bool:
    """Detect HackerOne's "page exceeds maximum records" error.

    The API refuses to paginate past 9999 records (HTTP 400), but still emits a
    `links.next` pointing beyond that limit. Reaching it means the program has
    more scopes than the API will ever serve, so pagination must stop there
    instead of failing the whole crawl.
    """
    if error.response.status_code != 400:
        return False

    try:
        payload = error.response.json()
    except ValueError:
        return False

    for err in payload.get("errors", []):
        if "exceeds the maximum" in str(err.get("detail", "")):
            return True

    return False


class HackerOneAPI(API):
    def __init__(self, username: str, token: str) -> None:
        """
        Initialize a new HackerOneAPI object with the given API credentials.

        Args:
            username (str): HackerOne API username.
            token (str): HackerOne API token.
        """
        super().__init__(base_url='https://api.hackerone.com')
        self.username = username
        self.token = token
        self.session.auth = (self.username, self.token)
        self.session.headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36'
        }
    
    def paginate(self, endpoint: str) -> List[dict]:
        results = []

        while endpoint:
            try:
                response_json = self.get(endpoint)  # Remove params; `next` already has them
            except httpx.HTTPStatusError as e:
                if _is_pagination_cap_error(e):
                    self.logger.warning(
                        f"Pagination stopped at {endpoint}: the API will not serve "
                        f"records past its maximum. Collected {len(results)} page(s) so far."
                    )
                    break
                raise
            results.append(response_json)

            next_link = response_json.get('links', {}).get('next')
            if not next_link:
                break
            
            # Ensure we use the full URL returned by `next`
            endpoint = next_link  # Use it directly, since it's already a full URL

        return results

    def program_info(self, scope: str) -> dict:
        """
        Gathering information of a scope with the HackerOne API.

        Args:
            scope (str): HackerOne program scope handle.

        Returns:
            dict: A dictionary representing the response JSON for scope information.
        """
        data = []
        for structured_scope in self.paginate(f"{self.base_url}/v1/hackers/programs/{scope}/structured_scopes"):
            if 'data' in structured_scope:
                data.extend(structured_scope['data'])

        return {"relationships": {"structured_scopes": {"data": data}}}

    def brief(self, results: dict) -> dict:
        return [
            {
                "handle": result.get('attributes', {}).get('handle', 'unknown'),
                "bounty": 1 if result.get('attributes', {}).get('offers_bounties', False) else 0,
                "active": 1 if result.get('attributes', {}).get('submission_state') == 'open' else 0,
                "assets": {
                    "in_scope": [
                        {
                            'identifier': scope.get('attributes', {}).get('asset_identifier', 'unknown'),
                            'type': scope.get('attributes', {}).get('asset_type', 'unknown')
                        }
                        for scope in result.get('relationships', {}).get('structured_scopes', {}).get('data', [])
                        if scope.get('attributes', {}).get('eligible_for_submission', False)
                    ],
                    "out_of_scope": [
                        {
                            'identifier': scope.get('attributes', {}).get('asset_identifier', 'unknown'),
                            'type': scope.get('attributes', {}).get('asset_type', 'unknown')
                        }
                        for scope in result.get('relationships', {}).get('structured_scopes', {}).get('data', [])
                        if not scope.get('attributes', {}).get('eligible_for_submission', True)
                    ],
                }
            } for result in results if isinstance(result, dict)
        ]
