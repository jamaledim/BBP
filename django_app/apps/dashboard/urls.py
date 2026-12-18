from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    # dashboard home
    path("", views.root_view, name="root"),
    path("dashboard/", views.dashboard_home, name="dashboard"),
    
    # webhook urls
    path('logs/', views.logs_view, name="logs"),
    path('logs/<int:log_id>/details', views.log_details_view, name="log_details"),
    path('logs/ip-lookup/<str:ip>', views.ip_lookup_view, name="ip_lookup"),
    path('logs/tokens/generate', views.generate_token_view, name="generate_token"),
    path('logs/tokens/<int:token_id>/revoke', views.revoke_token_view, name="revoke_token"),
    path('logs/tokens/<int:token_id>/delete', views.delete_token_view, name="delete_token"),
    
    # BXSS urls
    path('inbox', views.inbox_view, name='inbox'), # bxss inbox view
    path('inbox/reports/<int:report_id>', views.report_info_view, name='report_info_by_id'), # report info view
    
    # Watchtower urls
    path("watch/", views.watch_index_view, name="watch_index"),
    path("watch/create", views.watch_create_program, name="watch_create_program"),
    path("watch/<str:program_name>", views.watch_program_view, name="watch_program_view"),
    path("watch/<str:program_name>/edit", views.watch_edit_program_view, name="watch_edit_program_view"),
    path("watch/provider/<str:provider_name>", views.watch_provider_stats, name="watch_provider_stats"),
    path("watch/scope/<str:scope>", views.watch_scope_stats, name="watch_scope_stats"),
    
]
