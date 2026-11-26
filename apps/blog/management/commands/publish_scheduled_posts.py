from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone
from apps.blog.models import Post
from apps.blog.services import notify_subscribers


class Command(BaseCommand):
    help = "Publish due scheduled posts and notify active subscribers."

    def handle(self, *args, **options):
        due_posts = Post.objects.filter(published_at__lte=timezone.now()).filter(
            Q(status=Post.Status.SCHEDULED)
            | Q(status=Post.Status.PUBLISHED, notifications_sent_at__isnull=True)
        ).order_by("published_at")
        count = 0
        for post in due_posts.iterator():
            if post.status != Post.Status.PUBLISHED:
                post.status = Post.Status.PUBLISHED
                post.save(update_fields=["status", "updated_at"])
            notify_subscribers(post)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Published {count} scheduled post(s)."))
