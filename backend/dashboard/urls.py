from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("batches/", views.history, name="history"),
    path("batches/<int:pk>/", views.batch, name="batch"),
    path("batches/<int:pk>/approve/", views.approve_waiting, name="approve_waiting"),
    path("batches/<int:pk>/send/", views.send, name="send"),
    path("batches/<int:pk>/scripts/", views.scripts, name="scripts"),
    path("messages/<int:pk>/edit/", views.edit, name="edit"),
    path("messages/<int:pk>/approve/", views.approve, name="approve"),
    path("messages/<int:pk>/reject/", views.reject, name="reject"),
    path("messages/<int:pk>/reopen/", views.reopen, name="reopen"),
    path("length/<slug:language>/", views.length, name="length"),
    path("warnings/new/", views.add_warning, name="add_warning"),
    path("weather/", views.weather, name="weather"),
    path("reach/", views.reach_page, name="reach"),
    path("reach/summary/", views.reach_summary, name="reach_summary"),
    path("reach/reach.csv", views.reach_export, name="reach_export"),
    path("log/", views.log, name="log"),
]
