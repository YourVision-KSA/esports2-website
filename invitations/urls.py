from django.urls import path

from core import converters  # noqa: F401  (registers the "token" converter)

from . import views

urlpatterns = [
    path("<token:token>/", views.invite, name="invite"),
    path("<token:token>/badge/", views.invite_badge, name="invite-badge"),
]
