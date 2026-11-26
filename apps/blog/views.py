from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic import ListView
from .forms import PostForm
from .models import Category, Post
from apps.comments.forms import CommentForm
from .services import notify_subscribers


class PostListView(ListView):
    model = Post
    template_name = "blog/post_list.html"
    context_object_name = "posts"
    paginate_by = 8

    def get_queryset(self):
        return (
            Post.published.select_related("author", "author__author_profile", "category")
            .prefetch_related("tags")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        return context


def post_detail(request, slug):
    post = get_object_or_404(Post.objects.select_related("author", "category"), slug=slug)
    if not post.is_public and not (request.user.is_authenticated and (request.user.is_staff or request.user == post.author)):
        raise Http404
    comments = post.comments.filter(status="approved").select_related("author")
    form = CommentForm(request.POST or None)
    if request.method == "POST":
        if not post.is_public:
            raise Http404
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            if request.user.is_authenticated:
                comment.author = request.user
                if request.user.is_staff:
                    comment.status = comment.Status.APPROVED
            comment.save()
            messages.success(request, "Your comment was submitted for moderation.")
            return redirect(post.get_absolute_url() + "#comments")
    return render(request, "blog/post_detail.html", {"post": post, "comments": comments, "comment_form": form})


def category_list(request):
    return render(request, "blog/category_list.html", {"categories": Category.objects.all()})


def category_detail(request, slug):
    category = get_object_or_404(Category, slug=slug)
    posts = Post.published.filter(category=category).select_related("author")
    return render(request, "blog/category_detail.html", {"category": category, "posts": posts})


def tag_list(request, tag):
    posts = Post.published.filter(tags__slug=tag).select_related("author", "category")
    return render(request, "blog/tag_list.html", {"tag": tag, "posts": posts})


def search(request):
    query = request.GET.get("q", "").strip()
    posts = Post.published.none()
    if query:
        posts = Post.published.filter(
            Q(title__icontains=query) | Q(excerpt__icontains=query) | Q(body__icontains=query)
        ).distinct()
    return render(request, "blog/search_result.html", {"query": query, "posts": posts})


def _save_post(request, post=None):
    is_new = post is None
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if request.method == "POST" and form.is_valid():
        post = form.save(commit=False)
        if is_new:
            post.author = request.user
        post.save()
        form.save_m2m()
        if (
            post.status == Post.Status.PUBLISHED
            and post.published_at <= timezone.now()
            and post.notifications_sent_at is None
        ):
            notify_subscribers(post)
        messages.success(request, "Post saved.")
        return redirect(post.get_absolute_url() if post.is_public else "post_list")
    template = "blog/post_create.html" if is_new else "blog/post_update.html"
    return render(request, template, {"form": form, "post": post})


@login_required
def post_create(request):
    return _save_post(request)


@login_required
def post_update(request, slug):
    post = get_object_or_404(Post, slug=slug)
    if not (request.user.is_staff or request.user == post.author):
        raise Http404
    return _save_post(request, post)


@login_required
def post_delete(request, slug):
    post = get_object_or_404(Post, slug=slug)
    if not (request.user.is_staff or request.user == post.author):
        raise Http404
    if request.method == "POST":
        post.delete()
        messages.success(request, "Post deleted.")
        return redirect("post_list")
    return render(request, "blog/post_delete.html", {"post": post})


@login_required
def post_dashboard(request):
    posts = Post.objects.filter(author=request.user).select_related("category")
    if request.user.is_staff:
        posts = Post.objects.all().select_related("author", "category")
    return render(request, "blog/post_dashboard.html", {"posts": posts})
