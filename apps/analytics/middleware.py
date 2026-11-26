from django.db.models import F
from .models import SiteStatistics


class VisitorCountMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.path.startswith("/admin/")
            or request.path.startswith("/static/")
            or request.path.startswith("/media/")
            or request.session.get("visitor_counted")
        ):
            return self.get_response(request)
        SiteStatistics.objects.get_or_create(pk=1)
        SiteStatistics.objects.filter(pk=1).update(visitor_count=F("visitor_count") + 1)
        request.session["visitor_counted"] = True
        return self.get_response(request)
