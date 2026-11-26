from django.contrib import admin
from .models import AuthorProfile


@admin.register(AuthorProfile)
class AuthorProfileAdmin(admin.ModelAdmin):
    list_display = ["user", "website"]
    search_fields = ["user__username", "user__email"]
