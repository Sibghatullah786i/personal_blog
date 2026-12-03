import uuid

from django.conf import settings
from django.core.mail import EmailMessage
from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from .forms import SubscribeForm
from .models import Subscriber


@login_not_required
def subscribe(request):
    form = SubscribeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        subscriber, _ = Subscriber.objects.get_or_create(email=email)
        if not subscriber.is_active:
            subscriber.confirmation_token = uuid.uuid4()
            subscriber.save(update_fields=["confirmation_token"])
            confirm_url = (
                f"{settings.BLOG_BASE_URL}"
                f"{reverse('confirm_subscription', args=[subscriber.confirmation_token])}"
            )
            sent_count = EmailMessage(
                subject="Confirm your Fieldnotes subscription",
                body=render_to_string(
                    "subscription/email/confirm_subscription.txt",
                    {"confirm_url": confirm_url},
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[subscriber.email],
            ).send(fail_silently=False)
            if not sent_count:
                raise RuntimeError(
                    "The subscription confirmation was not accepted by the email backend."
                )
        messages.success(
            request, "If this address can be subscribed, confirmation instructions are on the way."
        )
        return redirect("subscribe")
    return render(request, "subscription/subscribe.html", {"form": form})


@login_not_required
def confirm_subscription(request, token):
    subscriber = get_object_or_404(Subscriber, confirmation_token=token, is_active=False)
    if request.method == "POST":
        subscriber.is_active = True
        subscriber.confirmation_token = None
        subscriber.save(update_fields=["is_active", "confirmation_token"])
        messages.success(request, "Your subscription has been confirmed.")
        return redirect("subscribe")
    return render(request, "subscription/confirm.html", {"subscriber": subscriber})


@login_not_required
def unsubscribe(request, token):
    subscriber = get_object_or_404(Subscriber, token=token)
    if request.method == "POST":
        subscriber.is_active = False
        subscriber.save(update_fields=["is_active"])
        messages.success(request, "You have been unsubscribed.")
        return redirect("home")
    return render(request, "subscription/unsubscribe.html", {"subscriber": subscriber})
