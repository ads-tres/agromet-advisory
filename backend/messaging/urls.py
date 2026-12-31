from django.urls import path

from . import views

urlpatterns = [
    path("sms/delivery/<str:secret>/<uuid:reference>/", views.delivery, name="sms_delivery"),
    path("sms/incoming/<str:secret>/", views.incoming, name="sms_incoming"),
    path("replies/", views.replies, name="replies"),
    path("replies/<int:pk>/read/", views.mark_read, name="mark_read"),
]
