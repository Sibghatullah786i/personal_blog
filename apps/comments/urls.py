from django.urls import path
from . import views

urlpatterns = [
    path("pending/", views.pending_comments, name="pending_comments"),
    path("<int:pk>/<str:action>/", views.moderate_comment, name="moderate_comment"),
]
