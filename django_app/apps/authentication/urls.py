from django.urls import re_path, path

from . import views

app_name = "authentication"

urlpatterns = [
    re_path(r'^login-*/$', views.login_user_view, name="login"),
    path("logout", views.logout_user_view, name="logout")
]