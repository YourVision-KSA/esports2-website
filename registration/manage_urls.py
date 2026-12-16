from django.urls import path

from core import converters  # noqa: F401  (registers the "token" converter)

from . import views

urlpatterns = [
    path("<token:token>/", views.manage, name="manage"),
    path("<token:token>/badge/", views.badge, name="manage-badge"),
    path("<token:token>/withdraw/", views.withdraw, name="manage-withdraw"),
]
