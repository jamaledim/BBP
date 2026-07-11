from typing import List
import logging
import os, sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from config import API, config

conf = config()

class Programs:
    """A class to retrieve public programs from Platforms."""

    def __init__(self, api: API) -> None:
        """
        Initialize a new PublicPrograms object with the given API object.

        Args:
            api (API): An API object used to send requests to the API.
        """
        self.api = api
        self.logger = logging.getLogger(self.__class__.__name__)
        self.results: List[dict] = []

    def get_hackerone_programs(self) -> List[dict]:
        """
        Retrieve all public programs from the HackerOne API.

        Returns:
            List[dict]: A list of dictionaries representing public programs.
        """
        endpoint = f'{self.api.base_url}/v1/hackers/programs'
        response_json = self.api.paginate(endpoint)

        for response in response_json:
            if 'data' in response:
                self.results.extend(response['data'])
            else:
                self.logger.error("Error: unexpected response format.")
                continue
        

        for scope in self.results:
            if not conf.get("WATCH_VDP") and not scope.get("attributes").get("offers_bounties"):
                self.results.remove(scope)
                continue
            scope_handle = scope.get('attributes').get('handle')
            response_json = self.api.program_info(scope_handle)
            
            if 'relationships' in response_json:
                scope['relationships'] = response_json['relationships']
            else:
                self.logger.error("Error: unexpected response format.")
                continue

        # self.save_results('hackerone.json')

        # self.results = self.api.brief(self.results)
        # self.save_results('brief/hackerone.json')
        return self.results

    def get_bugcrowd_programs(self) -> List[dict]:
        """
        Retrieve all public programs from the BugCrowd API.

        Returns:
            List[dict]: A list of dictionaries representing public programs.
        """
        categories = {
            'rdp': 'bug_bounty',
        }
        if conf.get("WATCH_VDP"):
            categories["vdp"] = "vdp"

        for category, category_key in categories.items():
            endpoint = f'{self.api.base_url}/engagements.json?category={category_key}'
            for response in self.api.paginate(endpoint):
                for engagement in response.get('engagements', []):
                    engagement['category'] = category
                    self.results.append(engagement)
                    
        self.results = [scope for scope in self.results if scope.get('accessStatus') == 'open']
        
        local_results = []
        for scope in self.results:
            scope_handle = scope.get('briefUrl', '').replace('https://bugcrowd.com/', '').strip('/')
            response_json = self.api.program_info(scope_handle)

            if response_json and response_json.get('status') != 'deleted':
                scope['target_groups'] = response_json.get('target_groups')
                scope['status'] = response_json.get('status', scope.get('status'))
                local_results.append(scope)
            else:
                self.logger.error("Error: unexpected response format.")
        self.results = local_results

        
    def get_yeswehack_programs(self) -> List[dict]:
        """
        Retrieve all public programs from the YesWeHack API.

        Returns:
            List[dict]: A list of dictionaries representing public programs.
        """
        endpoint = f'{self.api.base_url}/programs'
        response_json = self.api.paginate(endpoint)

        for response in response_json:
            if 'items' in response:
                self.results.extend(response['items'])
            else:
                self.logger.error("Error: unexpected response format.")
                continue

        for scope in self.results:
            if scope.get("vdp") and not conf.get("WATCH_VDP"):
                self.results.remove(scope)
                continue
            scope_handle = scope.get('slug')
            response_json = self.api.program_info(scope_handle)

            if 'scopes' in response_json:
                scope['scopes'] = response_json['scopes']
            else:
                self.logger.error("Error: unexpected response format.")
                continue

        # self.save_results('yeswehack.json')

        # self.results = self.api.brief(self.results)
        # self.save_results('brief/yeswehack.json')
        
        return self.results

    def get_intigriti_programs(self) -> List[dict]:
        """
        Retrieve all public programs from the Intigriti API.

        Returns:
            List[dict]: A list of dictionaries representing public programs.
        """
        endpoint = f'{self.api.base_url}/programs'

        response_json = self.api.paginate(endpoint)
        
        for response in response_json:
            if 'records' in response:
                self.results.extend(response['records'])
            else:
                self.logger.error("Error: unexpected response format.")
                continue

        self.results = [scope for scope in self.results if (scope['confidentialityLevel']['id'] == 4 or scope['confidentialityLevel']['id'] == 3)]

        # Exclude duplicate Intigriti program used for testing purposes
        self.results = [scope for scope in self.results if not (scope['handle'] == 'dummy' and scope['name'] == 'Test Program')]

        local_results = []
        for scope in self.results:
            scope_handle = scope.get('id')
            response_json = self.api.program_info(scope_handle)

            if 'domains' in response_json:
                scope['domains'] = response_json['domains']['content']
                local_results.append(scope)
            elif response_json['status'] == 403:
                continue
            else:
                self.logger.error("Error: unexpected response format.")
                continue

        self.results = local_results
        # self.save_results('intigriti.json')
        
        # self.results = self.api.brief(self.results)
        # self.save_results('brief/intigriti.json')

        return self.results

# if __name__ == '__main__':
#     main()
