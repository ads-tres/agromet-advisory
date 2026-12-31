from django.urls import path

from . import views

urlpatterns = [
    path("agents/", views.agents, name="agents"),
    path("agents/<int:pk>/code/", views.new_code, name="new_code"),
    path("agents/<int:pk>/switch/", views.switch, name="switch_agent"),
    path("reports/", views.reports, name="reports"),
    path("reports/field-reports.csv", views.export, name="export_reports"),
    path("reports/<int:pk>/", views.report, name="report"),
    path("reports/<int:pk>/photo/", views.photo, name="report_photo"),
    path("messages/<int:pk>/voice/", views.voice, name="voice"),
]
