from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.mail import send_mail as real_send_mail
from django.core.management.base import CommandError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from apps.comments.models import Comment
from apps.subscription.models import Subscriber
from .models import Post, PostNotification

User = get_user_model()


class PostVisibilityTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username="writer", password="pass12345")

    def create_post(self, title, status, published_at=None):
        return Post.objects.create(
            title=title,
            author=self.author,
            body="<p>Story body</p>",
            status=status,
            published_at=published_at or timezone.now(),
        )

    def test_only_published_posts_with_due_dates_are_public(self):
        published = self.create_post("Public story", Post.Status.PUBLISHED)
        self.create_post(
            "Future story", Post.Status.PUBLISHED, timezone.now() + timedelta(days=1)
        )
        self.create_post("Draft story", Post.Status.DRAFT)
        self.assertEqual(list(Post.published.all()), [published])
        self.assertEqual(self.client.get(published.get_absolute_url()).status_code, 200)

    def test_drafts_are_hidden_from_visitors_but_visible_to_the_author(self):
        draft = self.create_post("Private draft", Post.Status.DRAFT)
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 200)

    def test_comments_require_moderation_before_public_display(self):
        post = self.create_post("Story with comments", Post.Status.PUBLISHED)
        comment = Comment.objects.create(
            post=post, name="Reader", email="reader@example.com", body="A thoughtful note"
        )
        response = self.client.get(post.get_absolute_url())
        self.assertNotContains(response, "A thoughtful note")
        staff = User.objects.create_user(username="moderator", password="pass12345", is_staff=True)
        self.client.force_login(staff)
        self.client.post(f"/comments/{comment.pk}/approve/")
        self.assertContains(self.client.get(post.get_absolute_url()), "A thoughtful note")

    def test_comment_can_be_submitted_without_email(self):
        post = self.create_post("Story accepting comments", Post.Status.PUBLISHED)

        response = self.client.post(
            post.get_absolute_url(),
            {"name": "Reader", "email": "", "body": "A comment without email"},
        )

        self.assertRedirects(response, post.get_absolute_url() + "#comments")
        comment = Comment.objects.get(post=post)
        self.assertEqual(comment.email, "")

    def test_dashboard_creates_a_draft_for_the_logged_in_author(self):
        self.client.force_login(self.author)
        response = self.client.post(
            "/blog/new/",
            {
                "title": "My working draft",
                "excerpt": "",
                "body": "<p>Not ready yet</p>",
                "status": Post.Status.DRAFT,
                "published_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
                "category": "",
                "tags": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        draft = Post.objects.get(title="My working draft")
        self.assertEqual(draft.author, self.author)
        self.assertEqual(draft.status, Post.Status.DRAFT)
        self.assertContains(self.client.get("/blog/manage/"), "My working draft")

    def test_post_body_is_sanitized_before_it_is_saved_and_rendered(self):
        self.client.force_login(self.author)
        response = self.client.post(
            reverse("post_create"),
            {
                "title": "Unsafe content",
                "excerpt": "",
                "body": (
                    '<p>Allowed text</p><script>alert("xss")</script>'
                    '<img src="x" onerror="alert(1)">'
                    '<a href="javascript:alert(1)">unsafe link</a>'
                ),
                "status": Post.Status.PUBLISHED,
                "published_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
                "category": "",
                "tags": "",
            },
        )

        self.assertEqual(response.status_code, 302)
        post = Post.objects.get(title="Unsafe content")
        self.assertNotIn("<script", post.body)
        self.assertNotIn("onerror", post.body)
        self.assertNotIn("javascript:", post.body)
        self.assertIn("<p>Allowed text</p>", post.body)
        self.assertContains(self.client.get(post.get_absolute_url()), "Allowed text")

    def test_non_owner_cannot_edit_another_authors_post(self):
        post = self.create_post("Owned story", Post.Status.DRAFT)
        other_author = User.objects.create_user(username="other", password="pass12345")
        self.client.force_login(other_author)
        self.assertEqual(self.client.get(f"/blog/{post.slug}/edit/").status_code, 404)

    def test_author_can_update_their_post_without_changing_ownership(self):
        post = self.create_post("Original story", Post.Status.DRAFT)
        self.client.force_login(self.author)

        response = self.client.post(
            f"/blog/{post.slug}/edit/",
            {
                "title": "Updated story",
                "excerpt": "Updated summary",
                "body": "<p>Updated content</p>",
                "status": Post.Status.DRAFT,
                "published_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
                "category": "",
                "tags": "",
            },
        )

        self.assertEqual(response.status_code, 302)
        post.refresh_from_db()
        self.assertEqual(post.title, "Updated story")
        self.assertEqual(post.excerpt, "Updated summary")
        self.assertEqual(post.author, self.author)

    def test_author_must_confirm_post_deletion_with_post_request(self):
        post = self.create_post("Story to delete", Post.Status.DRAFT)
        self.client.force_login(self.author)

        confirmation = self.client.get(f"/blog/{post.slug}/delete/")
        self.assertEqual(confirmation.status_code, 200)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())

        response = self.client.post(f"/blog/{post.slug}/delete/")

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Post.objects.filter(pk=post.pk).exists())

    def test_non_owner_cannot_delete_another_authors_post(self):
        post = self.create_post("Owned story", Post.Status.DRAFT)
        other_author = User.objects.create_user(username="other", password="pass12345")
        self.client.force_login(other_author)

        response = self.client.post(f"/blog/{post.slug}/delete/")

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ScheduledPublishingTests(TestCase):
    def test_due_scheduled_post_is_published_and_subscribers_are_notified(self):
        author = User.objects.create_user(username="writer", password="pass12345")
        Subscriber.objects.create(email="reader@example.com", is_active=True)
        post = Post.objects.create(
            title="Scheduled story",
            author=author,
            body="<p>Content</p>",
            status=Post.Status.SCHEDULED,
            published_at=timezone.now() - timedelta(minutes=1),
        )

        call_command("publish_scheduled_posts")
        call_command("send_post_notifications")

        post.refresh_from_db()
        self.assertEqual(post.status, Post.Status.PUBLISHED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["reader@example.com"])
        call_command("publish_scheduled_posts")
        call_command("send_post_notifications")
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_notification_retries_failed_recipient_without_resending_successful_email(self):
        author = User.objects.create_user(username="writer", password="pass12345")
        first = Subscriber.objects.create(email="a-reader@example.com", is_active=True)
        second = Subscriber.objects.create(email="b-reader@example.com", is_active=True)
        post = Post.objects.create(
            title="Retryable story",
            author=author,
            body="<p>Content</p>",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        first_attempts = []

        def fail_first_recipient(*args, **kwargs):
            recipient = kwargs["recipient_list"][0]
            first_attempts.append(recipient)
            if recipient == first.email:
                raise OSError("Temporary mail failure")
            return real_send_mail(*args, **kwargs)

        with patch("apps.blog.services.send_mail", side_effect=fail_first_recipient):
            with self.assertRaises(CommandError):
                call_command("send_post_notifications")

        self.assertIsNotNone(PostNotification.objects.get(post=post, subscriber=second).sent_at)
        self.assertIsNone(post.notifications_sent_at)
        with patch("apps.blog.services.send_mail", wraps=real_send_mail) as retry_send:
            call_command("send_post_notifications")

        self.assertEqual(first_attempts.count(first.email), 1)
        self.assertEqual(retry_send.call_count, 1)
        self.assertEqual(retry_send.call_args.kwargs["recipient_list"], [first.email])
        post.refresh_from_db()
        self.assertIsNotNone(post.notifications_sent_at)
        self.assertEqual(len(mail.outbox), 2)

    def test_atom_and_rss_endpoints_are_available(self):
        self.assertEqual(self.client.get("/feed/rss/").status_code, 200)
        self.assertEqual(self.client.get("/feed/atom/").status_code, 200)
        self.assertEqual(self.client.get("/sitemap.xml").status_code, 200)
