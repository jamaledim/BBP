from django.urls import path, re_path
from . import views

app_name = 'bxss'

urlpatterns = [
    path('report', views.post_report, name='post_report'),
    
    # catch all other request and show report.js
    re_path(r'^.*$', views.index_view, name='catch_all')
]