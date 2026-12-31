from django.urls import path

from . import views

urlpatterns = [
    path("", views.farmer_list, name="farmers"),
    path("new/", views.register, name="register"),
    path("import/", views.import_list, name="import_farmers"),
    path("import/example.csv", views.import_example, name="import_example"),
    path("<int:pk>/", views.farmer, name="farmer"),
    path("<int:pk>/stop/", views.stop, name="stop_farmer"),
    path("<int:pk>/export/", views.export, name="export_farmer"),
    path("<int:pk>/delete/", views.delete, name="delete_farmer"),
]
