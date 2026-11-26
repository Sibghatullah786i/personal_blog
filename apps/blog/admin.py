from django.contrib import admin
from django.utils import timezone
from .models import Category, Post


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "author", "status", "published_at", "updated_at"]
    list_filter = ["status", "category", "created_at"]
    search_fields = ["title", "excerpt", "body", "author__username"]
    prepopulated_fields = {"slug": ("title",)}

    def save_model(self, request, obj, form, change):
        should_notify = (
            obj.status == Post.Status.PUBLISHED
            and obj.published_at <= timezone.now()
            and obj.notifications_sent_at is None
        )
        super().save_model(request, obj, form, change)
        if should_notify:
            from .services import notify_subscribers

            notify_subscribers(obj)
