from django.conf import settings
from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .middleware import LOGIN_TIME_SESSION_KEY
from .models import AuthorProfile, EmailVerificationStatus


@receiver(user_logged_in)
def record_login_time(sender, request, user, **kwargs):
    request.session[LOGIN_TIME_SESSION_KEY] = timezone.now().timestamp()


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_author_profile(sender, instance, created, **kwargs):
    if created:
        AuthorProfile.objects.get_or_create(user=instance)
        if instance.email:
            EmailVerificationStatus.objects.create(
                user=instance,
                email=instance.email,
                is_verified=instance.is_active,
            )
