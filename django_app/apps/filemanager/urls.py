from django.urls import path, re_path

from django_app.apps.filemanager import views

app_name = "filemanager"

urlpatterns = [
    path('home', views.home_view, name='home'),
    path('upload', views.upload_view, name="upload"),
    path('delete/<uuid:file_id>', views.delete_file_view, name="delete"),
    path('view/<uuid:file_id>', views.view_file_view, name='view'),
    path('download/<uuid:file_id>', views.download_file_view, name='download')
]