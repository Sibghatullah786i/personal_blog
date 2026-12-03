from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse


class PublicPagesTests(TestCase):
    def test_main_pages_render_without_content(self):
        for path in ["/", "/blog/", "/blog/categories/", "/about/", "/contact/", "/subscriptions/"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_contact_form_sends_email_with_reply_to(self):
        response = self.client.post(
            reverse("contact"),
            {
                "name": "Reader",
                "email": "reader@example.com",
                "message": "I enjoyed the latest post.",
            },
        )

        self.assertRedirects(response, reverse("contact"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["blog@example.com"])
        self.assertEqual(mail.outbox[0].reply_to, ["reader@example.com"])
        self.assertEqual(mail.outbox[0].body, "I enjoyed the latest post.")
