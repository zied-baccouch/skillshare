from django.urls import path

from . import views

app_name = "chat"

urlpatterns = [
    path("friends/", views.friends, name="friends"),
    path("", views.inbox, name="inbox"),
    path("<int:pk>/", views.inbox, name="conversation"),
    path("<int:pk>/messages/", views.message_list, name="messages"),
    path("<int:pk>/send/", views.send_message, name="send"),
    path("with/<str:username>/", views.start_direct, name="start"),
]
