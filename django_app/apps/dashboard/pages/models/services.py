from django_app.apps.utils.http_client import HTTPClient
from django.http import JsonResponse
from django.views import View
from urllib.parse import urlencode

class BaseServiceView(View):
    base_api_url = f"http://watch-fastapi:8001/api"
    client = HTTPClient(timeout=10)
    
    def get_params(self, request):
        """Extract common params from request.GET"""
        allowed_params = [
            "program", "scope", "provider", "fresh",
            "count", "limit", "page", "json", "tag", "title", "status", "tech"
        ]
        return {k: v for k, v in request.GET.items() if k in allowed_params}

    def get_api_path(self):
        raise NotImplementedError("Subclasses must define the API path")

    def fetch_data(self, path, params, method="GET"):
        url = f"{self.base_api_url}/{path}?{urlencode(params)}"
        response = self.client.request(method=method, url=url)
        if response:
            return response.json()
        else:
            return {"message": f"Failed to connect"}

    def get(self, request, *args, **kwargs):
        params = self.get_params(request)
        path = self.get_api_path()
        data = self.fetch_data(path, params)
        return JsonResponse(data, safe=False)
