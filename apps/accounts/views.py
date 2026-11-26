from django.contrib.auth.decorators import login_required
from django.contrib.auth import login
from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.contrib.auth import get_user_model
from apps.blog.models import Post
from .forms import AuthorProfileForm, RegistrationForm
from .models import AuthorProfile

User = get_user_model()


def register(request):
    if request.user.is_authenticated:
        return redirect("post_dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account has been created.")
        return redirect("post_dashboard")
    return render(request, "registration/register.html", {"form": form})


def author_posts(request, username):
    author = get_object_or_404(User, username=username)
    posts = Post.objects.published().filter(author=author)
    return render(request, "accounts/author_posts.html", {"author": author, "posts": posts})


def profile(request, username):
    author = get_object_or_404(User, username=username)
    profile, _ = AuthorProfile.objects.get_or_create(user=author)
    return render(request, "accounts/profile.html", {"author": author, "profile": profile})


@login_required
def profile_edit(request):
    profile, _ = AuthorProfile.objects.get_or_create(user=request.user)
    form = AuthorProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("author_profile", username=request.user.username)
    return render(request, "accounts/profile_edit.html", {"form": form})
