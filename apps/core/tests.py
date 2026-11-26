from django.test import TestCase


class PublicPagesTests(TestCase):
    def test_main_pages_render_without_content(self):
        for path in ["/", "/blog/", "/blog/categories/", "/about/", "/contact/", "/subscriptions/"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)
