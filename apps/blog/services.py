from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone
from apps.subscription.models import Subscriber


def notify_subscribers(post):
    for subscriber in Subscriber.objects.filter(is_active=True).iterator():
        send_mail(
            subject=f"New post: {post.title}",
            message=render_to_string(
                "subscription/email/new_post.txt",
                {"post": post, "subscriber": subscriber, "site_url": settings.BLOG_BASE_URL},
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[subscriber.email],
            fail_silently=False,
            html_message=render_to_string(
                "subscription/email/new_post.html",
                {"post": post, "subscriber": subscriber, "site_url": settings.BLOG_BASE_URL},
            ),
        )
    post.notifications_sent_at = timezone.now()
    post.save(update_fields=["notifications_sent_at", "updated_at"])
