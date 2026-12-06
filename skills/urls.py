from django.urls import path

from . import views

app_name = "skills"

urlpatterns = [
    path("", views.skill_list, name="list"),
    path("<int:pk>/", views.skill_detail, name="detail"),
    path("explore/", views.explore, name="explore"),
    path("matches/", views.matches, name="matches"),
    path("mine/", views.my_skills, name="my_skills"),
    path("mine/add/", views.userskill_create, name="add"),
    path("mine/<int:pk>/edit/", views.userskill_update, name="edit"),
    path("mine/<int:pk>/delete/", views.userskill_delete, name="delete"),
]
