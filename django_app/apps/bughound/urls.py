from django.urls import path
from django_app.apps.bughound import views

app_name = "bughound"

urlpatterns = [
    path("", views.BughoundIndex.as_view(), name="index"),
    path("fetch/", views.BughoundFetch.as_view(), name="fetch"),
    path("logs/", views.BughoundLogs.as_view(), name="logs"),
    path("logs/<int:log_id>/action/", views.BughoundLogAction.as_view(), name="log_action"),
    path("stats/", views.BughoundStats.as_view(), name="stats"),
    path("settings/", views.BughoundSettings.as_view(), name="settings"),
    path("changes/", views.BughoundChanges.as_view(), name="changes"),
    path("changes/<int:change_id>/", views.BughoundChangeDetail.as_view(), name="change_detail"),
    path("<str:platform>/", views.BughoundPrograms.as_view(), name="platform"),
    path("<str:platform>/<path:program_id>/", views.BughoundProgramDetail.as_view(), name="program_detail"),
]
