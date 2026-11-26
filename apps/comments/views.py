from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from .models import Comment


@staff_member_required
def pending_comments(request):
    comments = Comment.objects.filter(status=Comment.Status.PENDING).select_related("post")
    return render(request, "comments/comments_pending.html", {"comments": comments})


@staff_member_required
def moderate_comment(request, pk, action):
    if action not in {"approve", "reject"}:
        raise Http404
    comment = get_object_or_404(Comment, pk=pk)
    if request.method == "POST":
        if action == "approve":
            comment.status = Comment.Status.APPROVED
            comment.save(update_fields=["status"])
        else:
            comment.status = Comment.Status.REJECTED
            comment.save(update_fields=["status"])
    return redirect("pending_comments")
