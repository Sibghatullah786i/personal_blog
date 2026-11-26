from django.conf import settings
from django.db import models


class AuthorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="author_profile"
    )
    bio = models.TextField(blank=True)
    avatar = models.ImageField(upload_to="authors/", blank=True)
    website = models.URLField(blank=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username}'s profile"
