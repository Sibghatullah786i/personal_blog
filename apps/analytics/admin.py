from django.contrib import admin
from .models import SiteStatistics


@admin.register(SiteStatistics)
class SiteStatisticsAdmin(admin.ModelAdmin):
    list_display = ["visitor_count"]
    readonly_fields = ["visitor_count"]

    def has_add_permission(self, request):
        return not SiteStatistics.objects.exists()
