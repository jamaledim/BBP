from django.contrib import admin
from django.urls import path, include
from django_app.apps.dashboard.views import root_view
from django_app.core import settings
from django.conf.urls.static import static

urlpatterns = [
    path("admin/login/", root_view, name="admin_login"),
    path('admin/', admin.site.urls),
    path('auth/', include('django_app.apps.authentication.urls', namespace='authentication')),
    path('', include('django_app.apps.dashboard.urls', namespace='dashboard')),
    path('filemanager/', include('django_app.apps.filemanager.urls', namespace='filemanager')),
    path("cp/", include("django_app.apps.controlpanel.urls", namespace="controlpanel")),
    path("dynamic/", include("django_app.apps.dynamic.urls", namespace="dynamic")),
    path("bughound/", include("django_app.apps.bughound.urls", namespace="bughound")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)