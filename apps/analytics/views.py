from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from apps.blog.models import Post
from apps.comments.models import Comment
from apps.subscription.models import Subscriber
from .models import SiteStatistics


@staff_member_required
def dashboard(request):
    statistics = SiteStatistics.objects.filter(pk=1).first()
    context = {
        "visitor_count": statistics.visitor_count if statistics else 0,
        "published_count": Post.published.count(),
        "draft_count": Post.objects.filter(status=Post.Status.DRAFT).count(),
        "scheduled_count": Post.objects.filter(status=Post.Status.SCHEDULED).count(),
        "pending_comments": Comment.objects.filter(status=Comment.Status.PENDING).count(),
        "active_subscribers": Subscriber.objects.filter(is_active=True).count(),
    }
    return render(request, "analytics/dashboard.html", context)
