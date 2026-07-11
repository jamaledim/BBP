
from django_app.apps.dynamic import views
from django.urls import path

app_name = "dynamic"

urlpatterns = [
    path("chrome.png", views.DynamicIndex.as_view(), name="chromeATO")
]