from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import AuthorProfile

User = get_user_model()


class RegistrationTests(TestCase):
    def test_registration_creates_profile_and_logs_user_in(self):
        response = self.client.post(
            reverse("register"),
            {
                "username": "newwriter",
                "email": "writer@example.com",
                "first_name": "New",
                "last_name": "Writer",
                "password1": "Sailboat-Greenfield-72!",
                "password2": "Sailboat-Greenfield-72!",
            },
        )
        self.assertRedirects(response, reverse("post_dashboard"))
        user = User.objects.get(username="newwriter")
        self.assertTrue(user.is_authenticated)
        self.assertTrue(AuthorProfile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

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


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetTests(TestCase):
    def test_password_reset_email_contains_a_working_reset_link(self):
        user = User.objects.create_user(
            username="forgot", email="forgot@example.com", password="Old-Strong-River-82!Pass"
        )
        response = self.client.post(
            reverse("password_reset"), {"email": "forgot@example.com"}, follow=True
        )
        self.assertContains(response, "If an active account uses that email address")
        self.assertEqual(len(mail.outbox), 1)

        reset_url = next(
            line for line in mail.outbox[0].body.splitlines() if "/accounts/reset/" in line
        )
        response = self.client.get(reset_url, follow=True)
        self.assertContains(response, "Choose a new password")
        response = self.client.post(
            response.request["PATH_INFO"],
            {
                "new_password1": "New-Strong-River-82!Pass",
                "new_password2": "New-Strong-River-82!Pass",
            },
            follow=True,
        )
        self.assertContains(response, "Password updated")
        user.refresh_from_db()
        self.assertTrue(user.check_password("New-Strong-River-82!Pass"))
