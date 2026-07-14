from django.urls import path

from django_app.apps.controlpanel import views

app_name="controlpanel"

urlpatterns = [
    path("", views.CPIndex.as_view(), name="cp_index"),
    path('configure-scan/<uuid:program_id>/', views.ConfigureScan.as_view(), name='configure-scan'),
    path('results/<str:program_id>/', views.ResultsView.as_view(), name='results'),
    path('results/<str:program_id>/jobs/', views.JobDetailView.as_view(), name='job_detail'),
    path('results/<str:program_id>/<str:data_type>/', views.DataDetailView.as_view(), name='data_detail'),
    path('api/<str:data_type>/batch/<str:program_id>/', views.BatchApiView.as_view(), name='api_batch'),
    path('api/<str:data_type>/<path:subdomain>/', views.ApiDetailView.as_view(), name='api_detail'),
    path('programs', views.ProgramsActions.as_view(), name="programs_action"),
    path('scan', views.ScanTrigger.as_view(), name="scan_view"),
    path("jobs", views.JobsView.as_view(), name="jobs_view"),
    path("jobs/<str:program_id>/", views.JobsView.as_view(), name="program_jobs"),
    path("jobs/<uuid:scan_id>/action/", views.JobActionView.as_view(), name="job_action"),
    path("status/<str:program_id>/", views.JobStatusView.as_view(), name="program_status"),
    path("system-utils", views.SystemUtilsView.as_view(), name="system_utils"),
    path("settings", views.GlobalSettingsView.as_view(), name="global_settings"),
    path("api-docs", views.ApiDocsView.as_view(), name="api_docs"),
    path("events",                                        views.EventsView.as_view(),           name="events"),
    path("tracking",                                      views.GlobalTrackingView.as_view(),   name="global_tracking"),
    path("tracking/delete", views.DeletePeriodicView.as_view(), name="delete_periodic"),
    path("scan-all", views.ScanAllView.as_view(), name="scan_all"),
    path("scan-periodic", views.PeriodicScanView.as_view(), name="scan_periodic"),
    path("watch-fresh/", views.WatchFreshView.as_view(), name="watch_fresh"),
    path("watch-fresh/<uuid:program_id>/", views.WatchFreshConfigDetailView.as_view(), name="watch_fresh_config"),
    path("watch-fresh/<int:log_id>/", views.WatchFreshDetailView.as_view(), name="watch_fresh_detail"),
]