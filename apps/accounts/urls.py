from django.urls import path
from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("register/verify/", views.registration_verify, name="registration_verify"),
    path(
        "register/success/",
        views.registration_success,
        name="registration_success",
    ),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("<str:username>/", views.profile, name="author_profile"),
    path("<str:username>/posts/", views.author_posts, name="author_posts"),
]
