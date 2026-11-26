from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("<str:username>/", views.profile, name="author_profile"),
    path("<str:username>/posts/", views.author_posts, name="author_posts"),
]
