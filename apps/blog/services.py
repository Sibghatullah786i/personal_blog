from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone


def send_notification(notification):
    post = notification.post
    subscriber = notification.subscriber
    sent_count = send_mail(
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
    if not sent_count:
        raise RuntimeError(f"Email backend did not send a notification to {subscriber.email}.")

    notification.sent_at = timezone.now()
    notification.last_error = ""
    notification.save(update_fields=["sent_at", "last_error"])
