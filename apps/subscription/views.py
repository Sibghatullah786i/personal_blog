from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from .forms import SubscribeForm
from .models import Subscriber


def subscribe(request):
    form = SubscribeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        subscriber, created = Subscriber.objects.get_or_create(
            email=email, defaults={"is_active": True}
        )
        if not created and not subscriber.is_active:
            subscriber.is_active = True
            subscriber.save(update_fields=["is_active"])
        messages.success(request, "You are subscribed to new post updates.")
        return redirect("subscribe")
    return render(request, "subscription/subscribe.html", {"form": form})


def unsubscribe(request, token):
    subscriber = get_object_or_404(Subscriber, token=token)
    if request.method == "POST":
        subscriber.is_active = False
        subscriber.save(update_fields=["is_active"])
        messages.success(request, "You have been unsubscribed.")
        return redirect("home")
    return render(request, "subscription/unsubscribe.html", {"subscriber": subscriber})
