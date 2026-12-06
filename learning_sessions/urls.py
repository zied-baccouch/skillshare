from django.urls import path

from . import views

app_name = "learning_sessions"

urlpatterns = [
    path("", views.session_list, name="list"),
    path("new/<int:exchange_pk>/", views.session_create, name="create"),
    path("<int:pk>/", views.session_detail, name="detail"),
    path("<int:pk>/edit/", views.session_update, name="edit"),
    path("<int:pk>/confirm/", views.session_confirm, name="confirm"),
    path("<int:pk>/cancel/", views.session_cancel, name="cancel"),
    path("<int:pk>/complete/", views.session_complete, name="complete"),
    path("<int:pk>/review/", views.session_review, name="review"),
]
