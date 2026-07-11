from django.urls import re_path
from . import views

app_name = "webhook"

urlpatterns = [
   re_path(r'^.*$', views.create_hook_hit, name='catch_all')
]