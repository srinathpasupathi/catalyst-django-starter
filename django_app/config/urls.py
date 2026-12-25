from django.urls import path

from rota import views

urlpatterns = [path("", views.days, name="days")]
