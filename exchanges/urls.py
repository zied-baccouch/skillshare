from django.urls import path

from . import views

app_name = "exchanges"

urlpatterns = [
    path("", views.exchange_list, name="list"),
    path("new/<str:username>/", views.exchange_create, name="create"),
    path("<int:pk>/", views.exchange_detail, name="detail"),
    path("<int:pk>/accept/", views.exchange_respond, {"action": "accept"}, name="accept"),
    path("<int:pk>/decline/", views.exchange_respond, {"action": "decline"}, name="decline"),
    path("<int:pk>/cancel/", views.exchange_cancel, name="cancel"),
    path("<int:pk>/complete/", views.exchange_complete, name="complete"),
]
