import logging

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.blog.models import Post, PostNotification
from apps.blog.services import send_notification
from apps.subscription.models import Subscriber

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Send pending notifications for published posts; failed deliveries can be retried."

    def handle(self, *args, **options):
        sent = 0
        failures = 0

        posts = Post.published.filter(notifications_sent_at__isnull=True)
        for post in posts.iterator():
            for subscriber in Subscriber.objects.filter(is_active=True).iterator():
                PostNotification.objects.get_or_create(post=post, subscriber=subscriber)

            pending = PostNotification.objects.filter(
                post=post, subscriber__is_active=True, sent_at__isnull=True
            ).select_related("post", "subscriber")
            for notification in pending.iterator():
                notification.attempts += 1
                try:
                    send_notification(notification)
                except Exception as error:
                    notification.last_error = str(error)[:2000]
                    notification.save(update_fields=["attempts", "last_error"])
                    logger.exception(
                        "Post notification failed for post %s and subscriber %s",
                        post.pk,
                        notification.subscriber_id,
                    )
                    self.stderr.write(
                        f"Notification failed for {notification.subscriber.email}: {error}"
                    )
                    failures += 1
                else:
                    notification.save(update_fields=["attempts"])
                    sent += 1

            still_pending = PostNotification.objects.filter(
                post=post, subscriber__is_active=True, sent_at__isnull=True
            ).exists()
            if not still_pending:
                post.notifications_sent_at = timezone.now()
                post.save(update_fields=["notifications_sent_at", "updated_at"])

        if failures:
            raise CommandError(
                f"{failures} notification(s) failed; rerun this command to retry them."
            )
        self.stdout.write(self.style.SUCCESS(f"Sent {sent} post notification(s)."))
