from datetime import timedelta
import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from .middleware import LOGIN_TIME_SESSION_KEY
from .models import (
    AuthorProfile,
    EmailVerificationStatus,
    PasswordResetChallenge,
    RegistrationEmailChallenge,
)
from apps.blog.models import Post
from django.utils import timezone

User = get_user_model()


class LoginSessionTimeoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="writer", password="pass12345")
        self.client.force_login(self.user)

    def test_login_time_is_saved_in_session(self):
        self.assertIn(LOGIN_TIME_SESSION_KEY, self.client.session)

    def test_login_session_expires_after_the_absolute_limit(self):
        session = self.client.session
        session[LOGIN_TIME_SESSION_KEY] = (
            timezone.now().timestamp() - settings.LOGIN_SESSION_MAX_AGE - 1
        )
        session.save()

        response = self.client.get(reverse("post_dashboard"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('post_dashboard')}",
            fetch_redirect_response=False,
        )
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_session_remains_valid_before_the_limit(self):
        session = self.client.session
        session[LOGIN_TIME_SESSION_KEY] = (
            timezone.now().timestamp() - settings.LOGIN_SESSION_MAX_AGE + 1
        )
        session.save()

        response = self.client.get(reverse("post_dashboard"))

        self.assertEqual(response.status_code, 200)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    REGISTRATION_OTP_TIMEOUT=600,
    REGISTRATION_OTP_MAX_ATTEMPTS=5,
    REGISTRATION_OTP_MAX_REQUESTS=3,
    REGISTRATION_OTP_RATE_WINDOW=3600,
    REGISTRATION_OTP_RESEND_COOLDOWN=60,
)
class RegistrationTests(TestCase):
    def test_author_posts_lists_only_published_posts(self):
        author = User.objects.create_user(username="writer", password="pass12345")
        public_post = Post.objects.create(
            title="Public story",
            author=author,
            body="<p>Public content</p>",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        Post.objects.create(
            title="Private draft",
            author=author,
            body="<p>Draft content</p>",
            status=Post.Status.DRAFT,
            published_at=timezone.now(),
        )

        response = self.client.get(reverse("author_posts", args=[author.username]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, public_post.title)
        self.assertNotContains(response, "Private draft")

    def register_user(self, email="writer@outlook.com"):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newwriter",
                "email": email,
                "first_name": "New",
                "last_name": "Writer",
                "password1": "Sailboat-Greenfield-72!",
                "password2": "Sailboat-Greenfield-72!",
            },
        )
        return response

    def registration_code(self, email_index=0):
        match = re.search(r"(?<!\d)(\d{6})(?!\d)", mail.outbox[email_index].body)
        self.assertIsNotNone(match)
        return match.group(1)

    def test_registration_requires_email_verification_before_account_activation(self):
        response = self.register_user()
        self.assertRedirects(response, reverse("registration_verify"))
        user = User.objects.get(username="newwriter")
        self.assertFalse(user.is_active)
        self.assertFalse(user.email_verification.is_verified)
        self.assertTrue(AuthorProfile.objects.filter(user=user).exists())
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(mail.outbox[0].to, ["writer@outlook.com"])

        code = self.registration_code()
        challenge = RegistrationEmailChallenge.objects.get(user=user)
        self.assertTrue(check_password(code, challenge.code_hash))

        response = self.client.post(reverse("registration_verify"), {"code": code})
        self.assertRedirects(
            response,
            reverse("registration_success"),
            fetch_redirect_response=False,
        )
        user.refresh_from_db()
        challenge.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.email_verification.is_verified)
        self.assertIsNotNone(challenge.used_at)
        self.assertEqual(challenge.code_hash, "")

    def test_registration_rejects_malformed_email(self):
        response = self.register_user("not-an-email")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter a valid email address")
        self.assertFalse(User.objects.filter(username="newwriter").exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_registration_rejects_an_existing_email_case_insensitively(self):
        User.objects.create_user(
            username="existing", email="writer@example.com", password="Sailboat-Greenfield-72!"
        )
        response = self.client.post(
            reverse("register"),
            {
                "username": "another",
                "email": "WRITER@example.com",
                "password1": "Sailboat-Greenfield-72!",
                "password2": "Sailboat-Greenfield-72!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email address already exists.")
        self.assertFalse(User.objects.filter(username="another").exists())

    def test_user_creation_reserves_email_case_insensitively(self):
        User.objects.create_user(
            username="first-email",
            email="unique@example.com",
            password="Sailboat-Greenfield-72!",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="second-email",
                    email="UNIQUE@example.com",
                    password="Sailboat-Greenfield-72!",
                )

    def test_registration_verification_limits_incorrect_attempts(self):
        self.register_user()
        challenge = RegistrationEmailChallenge.objects.get(user__username="newwriter")
        wrong_code = "000000" if not check_password("000000", challenge.code_hash) else "000001"

        for _ in range(settings.REGISTRATION_OTP_MAX_ATTEMPTS):
            response = self.client.post(
                reverse("registration_verify"),
                {"code": wrong_code},
            )

        self.assertContains(response, "Too many attempts")
        challenge.refresh_from_db()
        self.assertEqual(challenge.attempts, settings.REGISTRATION_OTP_MAX_ATTEMPTS)
        self.assertIsNotNone(challenge.invalidated_at)
        self.assertEqual(challenge.code_hash, "")
        self.assertFalse(challenge.user.is_active)

    def test_registration_verification_rejects_expired_code(self):
        self.register_user()
        challenge = RegistrationEmailChallenge.objects.get(user__username="newwriter")
        code = self.registration_code()
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=["expires_at"])

        response = self.client.post(
            reverse("registration_verify"),
            {"code": code},
        )

        self.assertContains(response, "invalid, expired, or already used")
        challenge.refresh_from_db()
        self.assertIsNotNone(challenge.invalidated_at)
        self.assertFalse(challenge.user.is_active)

    def test_registration_resend_honors_cooldown_and_sends_a_new_code(self):
        self.register_user()
        response = self.client.post(
            reverse("registration_verify"),
            {"action": "resend"},
        )
        self.assertContains(response, "Please wait before requesting another")
        self.assertEqual(len(mail.outbox), 1)

        RegistrationEmailChallenge.objects.filter(
            user__username="newwriter"
        ).update(created_at=timezone.now() - timedelta(seconds=61))
        response = self.client.post(
            reverse("registration_verify"),
            {"action": "resend"},
        )
        self.assertRedirects(
            response,
            reverse("registration_verify"),
            fetch_redirect_response=False,
        )
        self.assertEqual(len(mail.outbox), 2)
        new_code = self.registration_code(email_index=1)
        new_challenge = RegistrationEmailChallenge.objects.latest("created_at")
        self.assertTrue(check_password(new_code, new_challenge.code_hash))
        self.assertEqual(len(mail.outbox), 2)

    def test_registration_resend_enforces_hourly_limit(self):
        self.register_user()
        for expected_count in (2, 3):
            RegistrationEmailChallenge.objects.filter(
                user__username="newwriter"
            ).update(created_at=timezone.now() - timedelta(seconds=61))
            response = self.client.post(
                reverse("registration_verify"),
                {"action": "resend"},
            )
            self.assertRedirects(
                response,
                reverse("registration_verify"),
                fetch_redirect_response=False,
            )
            self.assertEqual(len(mail.outbox), expected_count)

        RegistrationEmailChallenge.objects.filter(
            user__username="newwriter"
        ).update(created_at=timezone.now() - timedelta(seconds=61))
        response = self.client.post(
            reverse("registration_verify"),
            {"action": "resend"},
        )
        self.assertContains(response, "Too many verification emails")
        self.assertEqual(len(mail.outbox), settings.REGISTRATION_OTP_MAX_REQUESTS)

    def test_registration_email_delivery_failure_leaves_account_inactive(self):
        with self.assertLogs("apps.accounts.views", level="ERROR"):
            with patch(
                "apps.accounts.views.EmailMultiAlternatives.send",
                side_effect=OSError("SMTP unavailable"),
            ):
                response = self.register_user()

        self.assertRedirects(response, reverse("registration_verify"))
        user = User.objects.get(username="newwriter")
        self.assertFalse(user.is_active)
        challenge = RegistrationEmailChallenge.objects.get(user=user)
        self.assertIsNotNone(challenge.invalidated_at)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_RESET_OTP_TIMEOUT=600,
    PASSWORD_RESET_OTP_MAX_ATTEMPTS=5,
    PASSWORD_RESET_MAX_REQUESTS=3,
    PASSWORD_RESET_RATE_WINDOW=3600,
    PASSWORD_RESET_RESEND_COOLDOWN=60,
)
class PasswordResetTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            username="forgot",
            email="Forgot@Example.com",
            password="Old-Strong-River-82!Pass",
        )
        self.user = user

    def request_code(self, email=None):
        return self.client.post(
            reverse("password_reset"),
            {"email": email or self.user.email},
            follow=True,
        )

    def sent_code(self):
        match = re.search(r"(?<!\d)(\d{6})(?!\d)", mail.outbox[0].body)
        self.assertIsNotNone(match)
        return match.group(1)

    def test_password_reset_uses_registered_email_and_hashed_single_use_code(self):
        response = self.request_code("forgot@example.com")
        self.assertContains(response, "If an active account is registered")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertIn("text/html", [content_type for _, content_type in mail.outbox[0].alternatives])

        code = self.sent_code()
        challenge = PasswordResetChallenge.objects.get(user=self.user)
        self.assertNotEqual(challenge.code_hash, code)
        self.assertTrue(check_password(code, challenge.code_hash))

        response = self.client.post(reverse("password_reset_done"), {"code": code})
        self.assertRedirects(
            response,
            reverse("password_reset_confirm"),
            fetch_redirect_response=False,
        )
        response = self.client.get(reverse("password_reset_confirm"))
        self.assertContains(response, "Choose a new password")
        new_password = "New-Strong-River-82!Pass"
        response = self.client.post(
            reverse("password_reset_confirm"),
            {
                "new_password1": new_password,
                "new_password2": "A-different-password-92!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The two password fields")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Old-Strong-River-82!Pass"))

        response = self.client.post(
            reverse("password_reset_confirm"),
            {
                "new_password1": new_password,
                "new_password2": new_password,
            },
        )
        self.assertRedirects(
            response,
            reverse("password_reset_complete"),
            fetch_redirect_response=False,
        )
        self.assertContains(
            self.client.get(reverse("password_reset_complete")),
            "Password updated",
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        challenge.refresh_from_db()
        self.assertIsNotNone(challenge.used_at)
        self.assertEqual(challenge.code_hash, "")

        response = self.client.post(reverse("password_reset_done"), {"code": code})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "invalid, expired, or already used")

    def test_unknown_email_gets_same_generic_response_without_sending_email(self):
        known_response = self.request_code()
        unknown_response = self.client.post(
            reverse("password_reset"),
            {"email": "not-registered@example.com"},
            follow=True,
        )

        self.assertEqual(known_response.status_code, unknown_response.status_code)
        self.assertContains(known_response, "If an active account is registered")
        self.assertContains(unknown_response, "If an active account is registered")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

    def test_unverified_account_does_not_receive_a_password_reset_code(self):
        self.user.email_verification.is_verified = False
        self.user.email_verification.save(update_fields=["is_verified"])

        response = self.request_code()

        self.assertContains(response, "If an active account is registered")
        self.assertEqual(len(mail.outbox), 0)
    def test_delivery_failure_keeps_generic_response_and_is_logged(self):
        with self.assertLogs("apps.accounts.views", level="ERROR"):
            with patch(
                "apps.accounts.views.EmailMultiAlternatives.send",
                side_effect=OSError("SMTP unavailable"),
            ):
                response = self.request_code()

        self.assertContains(response, "If an active account is registered")
        self.assertEqual(len(mail.outbox), 0)
        challenge = PasswordResetChallenge.objects.get(user=self.user)
        self.assertIsNotNone(challenge.invalidated_at)

    def test_expired_code_is_rejected(self):
        self.request_code()
        code = self.sent_code()
        challenge = PasswordResetChallenge.objects.get(user=self.user)
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=["expires_at"])

        response = self.client.post(reverse("password_reset_done"), {"code": code})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "invalid, expired, or already used")
        challenge.refresh_from_db()
        self.assertIsNotNone(challenge.invalidated_at)

    def test_incorrect_code_attempts_are_limited(self):
        self.request_code()
        code = self.sent_code()
        wrong_code = "000000" if code != "000000" else "000001"

        for _ in range(settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS):
            response = self.client.post(
                reverse("password_reset_done"),
                {"code": wrong_code},
            )
        self.assertContains(response, "Too many attempts")

        challenge = PasswordResetChallenge.objects.get(user=self.user)
        self.assertEqual(challenge.attempts, settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS)
        self.assertIsNotNone(challenge.invalidated_at)
        self.assertEqual(challenge.code_hash, "")

    def test_resend_cooldown_and_hourly_limit(self):
        self.request_code()
        first_code = self.sent_code()
        self.request_code()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.sent_code(), first_code)

        for _ in range(2):
            PasswordResetChallenge.objects.filter(user=self.user).update(
                created_at=timezone.now() - timedelta(seconds=61)
            )
            self.request_code()
        self.assertEqual(len(mail.outbox), settings.PASSWORD_RESET_MAX_REQUESTS)
        self.assertEqual(
            PasswordResetChallenge.objects.filter(user=self.user).count(),
            settings.PASSWORD_RESET_MAX_REQUESTS,
        )
