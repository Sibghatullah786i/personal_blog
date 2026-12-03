from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.core.mail import EmailMessage
from django.shortcuts import redirect, render
from django.conf import settings
from apps.blog.models import Category, Post


class ContactForm(forms.Form):
    name = forms.CharField(max_length=100)
    email = forms.EmailField()
    message = forms.CharField(widget=forms.Textarea, max_length=5000)


@login_not_required
def home(request):
    posts = Post.published.select_related("author", "category")[:6]
    return render(request, "core/home.html", {"posts": posts, "categories": Category.objects.all()})


@login_not_required
def about(request):
    return render(request, "core/about.html")


@login_not_required
def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        sent_count = EmailMessage(
            subject=f"Blog contact from {form.cleaned_data['name']}",
            body=form.cleaned_data["message"],
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[settings.DEFAULT_FROM_EMAIL],
            reply_to=[form.cleaned_data["email"]],
        ).send(fail_silently=False)
        if not sent_count:
            raise RuntimeError("The contact message was not accepted by the email backend.")
        messages.success(request, "Thanks for getting in touch.")
        return redirect("contact")
    return render(request, "core/contact.html", {"form": form})
