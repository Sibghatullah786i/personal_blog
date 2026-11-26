from django.urls import path
from . import views

urlpatterns = [
    path("", views.PostListView.as_view(), name="post_list"),
    path("search/", views.search, name="search"),
    path("manage/", views.post_dashboard, name="post_dashboard"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/<slug:slug>/", views.category_detail, name="category_detail"),
    path("tags/<slug:tag>/", views.tag_list, name="tag_list"),
    path("new/", views.post_create, name="post_create"),
    path("<slug:slug>/edit/", views.post_update, name="post_update"),
    path("<slug:slug>/delete/", views.post_delete, name="post_delete"),
    path("<slug:slug>/", views.post_detail, name="post_detail"),
]
