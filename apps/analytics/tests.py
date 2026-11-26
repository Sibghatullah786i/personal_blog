from django.contrib.auth import get_user_model
from django.test import TestCase
from .models import SiteStatistics


class VisitorCountingTests(TestCase):
    def test_a_session_counts_once_across_page_requests(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.client.get("/about/")
        self.assertEqual(SiteStatistics.objects.get(pk=1).visitor_count, 1)

    def test_analytics_dashboard_is_staff_only(self):
        user = get_user_model().objects.create_user(username="reader", password="pass12345")
        self.client.force_login(user)
        self.assertEqual(self.client.get("/analytics/").status_code, 302)
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        self.assertEqual(self.client.get("/analytics/").status_code, 200)
