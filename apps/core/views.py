from django import forms
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.conf import settings
from apps.blog.models import Category, Post


class ContactForm(forms.Form):
    name = forms.CharField(max_length=100)
    email = forms.EmailField()
    message = forms.CharField(widget=forms.Textarea, max_length=5000)


def home(request):
    posts = Post.published.select_related("author", "category")[:6]
    return render(request, "core/home.html", {"posts": posts, "categories": Category.objects.all()})


def about(request):
    return render(request, "core/about.html")


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        send_mail(
            subject=f"Blog contact from {form.cleaned_data['name']}",
            message=form.cleaned_data["message"],
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.DEFAULT_FROM_EMAIL],
            fail_silently=False,
            reply_to=[form.cleaned_data["email"]],
        )
        messages.success(request, "Thanks for getting in touch.")
        return redirect("contact")
    return render(request, "core/contact.html", {"form": form})
