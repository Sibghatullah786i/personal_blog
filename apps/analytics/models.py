from django.db import models


class SiteStatistics(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    visitor_count = models.PositiveBigIntegerField(default=0)

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.visitor_count} visitors"
