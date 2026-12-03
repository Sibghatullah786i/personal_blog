import uuid

from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Subscriber


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SubscriptionTests(TestCase):
    def test_signup_normalizes_address_and_activates_only_after_confirmation(self):
        response = self.client.post(
            reverse("subscribe"), {"email": " READER@Example.COM "}
        )

        self.assertRedirects(response, reverse("subscribe"))
        subscriber = Subscriber.objects.get()
        self.assertEqual(subscriber.email, "reader@example.com")
        self.assertFalse(subscriber.is_active)
        self.assertEqual(len(mail.outbox), 1)
        confirmation_path = reverse(
            "confirm_subscription", args=[subscriber.confirmation_token]
        )

        self.assertEqual(self.client.get(confirmation_path).status_code, 200)
        response = self.client.post(confirmation_path)

        self.assertRedirects(response, reverse("subscribe"))
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.is_active)
        self.assertIsNone(subscriber.confirmation_token)

    def test_inactive_subscriber_can_resubscribe_with_a_new_confirmation(self):
        subscriber = Subscriber.objects.create(
            email="reader@example.com", token=uuid.uuid4(), is_active=False
        )

        response = self.client.post(
            reverse("subscribe"), {"email": "READER@example.com"}
        )

        self.assertRedirects(response, reverse("subscribe"))
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.is_active)
        self.assertIsNotNone(subscriber.confirmation_token)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(Subscriber.objects.count(), 1)

    def test_case_insensitive_database_constraint_prevents_duplicate_addresses(self):
        Subscriber.objects.create(email="reader@example.com")
        collision = Subscriber.objects.create(email="other@example.com")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Subscriber.objects.filter(pk=collision.pk).update(
                    email="READER@example.com"
                )
