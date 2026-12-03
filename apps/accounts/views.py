import logging
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required, login_required
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import EmailMultiAlternatives
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from apps.blog.models import Post
from .forms import (
    AuthorProfileForm,
    PasswordResetOTPForm,
    PasswordResetRequestForm,
    RegistrationOTPForm,
    RegistrationForm,
)
from .models import (
    AuthorProfile,
    EmailVerificationStatus,
    PasswordResetChallenge,
    RegistrationEmailChallenge,
)

User = get_user_model()
PASSWORD_RESET_CHALLENGE_SESSION_KEY = "password_reset_challenge_id"
REGISTRATION_CHALLENGE_SESSION_KEY = "registration_email_challenge_id"
logger = logging.getLogger(__name__)


@login_not_required
def register(request):
    if request.user.is_authenticated:
        return redirect("post_dashboard")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = form.save(commit=False)
                user.is_active = False
                user.save()
                form.save_m2m()
                challenge, code = _new_registration_challenge(user)
                sent = _deliver_registration_code(challenge, code)
                if not sent:
                    _invalidate_registration_challenge(challenge, timezone.now())
        except IntegrityError:
            if not (
                User.objects.filter(email__iexact=form.cleaned_data["email"]).exists()
                or EmailVerificationStatus.objects.filter(
                    email=form.cleaned_data["email"]
                ).exists()
            ):
                raise
            form.add_error(
                "email",
                "An account with this email address already exists.",
            )
            return render(request, "registration/register.html", {"form": form})

        request.session[REGISTRATION_CHALLENGE_SESSION_KEY] = challenge.pk
        if not sent:
            messages.error(
                request,
                "We couldn't send a verification email. Use the resend option to try again.",
            )
        return redirect("registration_verify")
    return render(request, "registration/register.html", {"form": form})


def _new_registration_challenge(user):
    now = timezone.now()
    code = f"{secrets.randbelow(1_000_000):06d}"
    challenge = RegistrationEmailChallenge.objects.create(
        user=user,
        code_hash=make_password(code),
        expires_at=now + timedelta(seconds=settings.REGISTRATION_OTP_TIMEOUT),
    )
    return challenge, code


def _deliver_registration_code(challenge, code):
    user = challenge.user
    context = {
        "application_name": "Fieldnotes",
        "code": code,
        "expires_in_minutes": (settings.REGISTRATION_OTP_TIMEOUT + 59) // 60,
    }
    email = EmailMultiAlternatives(
        subject="Verify your Fieldnotes email address",
        body=render_to_string("registration/registration_otp_email.txt", context),
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    email.attach_alternative(
        render_to_string("registration/registration_otp_email.html", context),
        "text/html",
    )
    try:
        sent_count = email.send(fail_silently=False)
    except Exception:
        logger.exception("Registration verification email failed for user id %s", user.pk)
        return False
    if sent_count != 1:
        logger.error(
            "Email backend did not accept a registration verification message for user id %s",
            user.pk,
        )
        return False
    return True


def _invalidate_registration_challenge(challenge, now):
    challenge.invalidated_at = now
    challenge.code_hash = ""
    challenge.save(update_fields=["attempts", "invalidated_at", "code_hash"])


def _session_registration_challenge(request, *, for_update=False):
    challenge_id = request.session.get(REGISTRATION_CHALLENGE_SESSION_KEY)
    try:
        challenge_id = int(challenge_id)
    except (TypeError, ValueError):
        return None

    challenges = RegistrationEmailChallenge.objects.select_related("user")
    if for_update:
        challenges = challenges.select_for_update()
    return challenges.filter(
        pk=challenge_id,
        user__is_active=False,
        user__email_verification__is_verified=False,
    ).first()


@login_not_required
def registration_verify(request):
    if request.user.is_authenticated:
        return redirect("post_dashboard")
    form = RegistrationOTPForm(request.POST or None)
    if request.method == "POST":
        if request.POST.get("action") == "resend":
            now = timezone.now()
            with transaction.atomic():
                challenge = _session_registration_challenge(request, for_update=True)
                if challenge is None:
                    form.add_error(None, "This verification session has expired.")
                else:
                    user = User.objects.select_for_update().filter(
                        pk=challenge.user_id,
                        is_active=False,
                        email_verification__is_verified=False,
                    ).first()
                    if user is None:
                        form.add_error(None, "This verification session has expired.")
                    else:
                        window_start = now - timedelta(
                            seconds=settings.REGISTRATION_OTP_RATE_WINDOW
                        )
                        recent = RegistrationEmailChallenge.objects.filter(
                            user=user,
                            created_at__gte=window_start,
                        )
                        latest = recent.order_by("-created_at").first()
                        if recent.count() >= settings.REGISTRATION_OTP_MAX_REQUESTS:
                            form.add_error(
                                None,
                                "Too many verification emails were requested. Try again later.",
                            )
                        elif (
                            latest is not None
                            and latest.created_at
                            > now
                            - timedelta(
                                seconds=settings.REGISTRATION_OTP_RESEND_COOLDOWN
                            )
                        ):
                            form.add_error(
                                None,
                                "Please wait before requesting another verification email.",
                            )
                        else:
                            new_challenge, new_code = _new_registration_challenge(user)
                            if _deliver_registration_code(new_challenge, new_code):
                                RegistrationEmailChallenge.objects.filter(
                                    user=user,
                                    invalidated_at__isnull=True,
                                    used_at__isnull=True,
                                ).exclude(pk=new_challenge.pk).update(
                                    invalidated_at=now,
                                    code_hash="",
                                )
                                request.session[REGISTRATION_CHALLENGE_SESSION_KEY] = (
                                    new_challenge.pk
                                )
                                messages.success(request, "A new verification code was sent.")
                            else:
                                _invalidate_registration_challenge(new_challenge, now)
                                form.add_error(
                                    None,
                                    "We couldn't send the verification email. Try again later.",
                                )
            if not form.errors:
                return redirect("registration_verify")
        else:
            now = timezone.now()
            verified = False
            with transaction.atomic():
                challenge = _session_registration_challenge(request, for_update=True)
                if challenge is None:
                    form.add_error(None, "This code is invalid, expired, or already used.")
                elif challenge.invalidated_at is not None or challenge.used_at is not None:
                    form.add_error(None, "This code is invalid, expired, or already used.")
                elif challenge.expires_at <= now:
                    _invalidate_registration_challenge(challenge, now)
                    form.add_error(None, "This code is invalid, expired, or already used.")
                elif challenge.attempts >= settings.REGISTRATION_OTP_MAX_ATTEMPTS:
                    _invalidate_registration_challenge(challenge, now)
                    form.add_error(
                        None,
                        "Too many attempts. Request a new verification code.",
                    )
                else:
                    form_is_valid = form.is_valid()
                    code = form.cleaned_data.get("code", "") if form_is_valid else ""
                    challenge.attempts += 1
                    if (
                        form_is_valid
                        and re.fullmatch(r"[0-9]{6}", code)
                        and check_password(code, challenge.code_hash)
                    ):
                        user = User.objects.select_for_update().get(pk=challenge.user_id)
                        user.email_verification.is_verified = True
                        user.email_verification.save(update_fields=["is_verified"])
                        user.is_active = True
                        user.save(update_fields=["is_active"])
                        challenge.used_at = now
                        challenge.code_hash = ""
                        challenge.save(
                            update_fields=["attempts", "used_at", "code_hash"]
                        )
                        RegistrationEmailChallenge.objects.filter(
                            user=user,
                            used_at__isnull=True,
                            invalidated_at__isnull=True,
                        ).exclude(pk=challenge.pk).update(
                            invalidated_at=now,
                            code_hash="",
                        )
                        verified = True
                    else:
                        if challenge.attempts >= settings.REGISTRATION_OTP_MAX_ATTEMPTS:
                            _invalidate_registration_challenge(challenge, now)
                            form.add_error(
                                None,
                                "Too many attempts. Request a new verification code.",
                            )
                        else:
                            challenge.save(update_fields=["attempts"])
                            form.add_error(None, "That verification code is incorrect.")

            if verified:
                request.session.pop(REGISTRATION_CHALLENGE_SESSION_KEY, None)
                return redirect("registration_success")

    challenge = _session_registration_challenge(request)
    if challenge is None:
        messages.error(request, "Start registration again to verify your email.")
        return redirect("register")
    return render(
        request,
        "registration/registration_verify.html",
        {
            "form": form,
            "otp_timeout_minutes": (settings.REGISTRATION_OTP_TIMEOUT + 59) // 60,
        },
    )


@login_not_required
def registration_success(request):
    return render(request, "registration/registration_success.html")


@login_not_required
def author_posts(request, username):
    author = get_object_or_404(User, username=username)
    posts = Post.published.filter(author=author)
    return render(request, "accounts/author_posts.html", {"author": author, "posts": posts})


@login_not_required
def profile(request, username):
    author = get_object_or_404(User, username=username)
    profile, _ = AuthorProfile.objects.get_or_create(user=author)
    return render(request, "accounts/profile.html", {"author": author, "profile": profile})


@login_required
def profile_edit(request):
    profile, _ = AuthorProfile.objects.get_or_create(user=request.user)
    form = AuthorProfileForm(request.POST or None, request.FILES or None, instance=profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your profile has been updated.")
        return redirect("author_profile", username=request.user.username)
    return render(request, "accounts/profile_edit.html", {"form": form})


@login_not_required
def password_reset_request(request):
    form = PasswordResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
        user = User.objects.filter(
            email__iexact=form.cleaned_data["email"],
            is_active=True,
            email_verification__is_verified=True,
            email_verification__email__iexact=form.cleaned_data["email"],
        ).first()
        if user is not None:
            now = timezone.now()
            request_limit = settings.PASSWORD_RESET_MAX_REQUESTS
            rate_window = timedelta(seconds=settings.PASSWORD_RESET_RATE_WINDOW)
            cooldown = timedelta(seconds=settings.PASSWORD_RESET_RESEND_COOLDOWN)

            with transaction.atomic():
                user = User.objects.select_for_update().filter(
                    pk=user.pk,
                    is_active=True,
                ).first()
                if user is not None:
                    retention_seconds = max(
                        settings.PASSWORD_RESET_RATE_WINDOW,
                        settings.PASSWORD_RESET_OTP_TIMEOUT,
                    )
                    PasswordResetChallenge.objects.filter(
                        user=user,
                        created_at__lt=now - timedelta(seconds=retention_seconds),
                    ).delete()
                    recent_challenges = PasswordResetChallenge.objects.filter(
                        user=user,
                        created_at__gte=now - rate_window,
                    )
                    active_challenge = PasswordResetChallenge.objects.filter(
                        user=user,
                        invalidated_at__isnull=True,
                        used_at__isnull=True,
                        expires_at__gt=now,
                    ).order_by("-created_at").first()
                    can_send = (
                        recent_challenges.count() < request_limit
                        and not recent_challenges.filter(
                            created_at__gte=now - cooldown
                        ).exists()
                    )

                    if can_send:
                        code = f"{secrets.randbelow(1_000_000):06d}"
                        challenge = PasswordResetChallenge.objects.create(
                            user=user,
                            code_hash=make_password(code),
                            expires_at=now
                            + timedelta(seconds=settings.PASSWORD_RESET_OTP_TIMEOUT),
                        )
                        context = {
                            "application_name": "Fieldnotes",
                            "code": code,
                            "expires_in_minutes": (
                                settings.PASSWORD_RESET_OTP_TIMEOUT + 59
                            )
                            // 60,
                        }
                        email = EmailMultiAlternatives(
                            subject="Your Fieldnotes password reset code",
                            body=render_to_string(
                                "registration/password_reset_otp_email.txt",
                                context,
                            ),
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            to=[user.email],
                        )
                        email.attach_alternative(
                            render_to_string(
                                "registration/password_reset_otp_email.html",
                                context,
                            ),
                            "text/html",
                        )
                        try:
                            sent_count = email.send(fail_silently=False)
                        except Exception:
                            logger.exception(
                                "Password reset email delivery failed for user id %s",
                                user.pk,
                            )
                            sent_count = 0
                            delivery_error_logged = True
                        else:
                            delivery_error_logged = False

                        if sent_count == 1:
                            PasswordResetChallenge.objects.filter(
                                user=user,
                                invalidated_at__isnull=True,
                                used_at__isnull=True,
                            ).exclude(pk=challenge.pk).update(
                                invalidated_at=now,
                                code_hash="",
                            )
                            request.session[PASSWORD_RESET_CHALLENGE_SESSION_KEY] = (
                                challenge.pk
                            )
                        else:
                            if not delivery_error_logged:
                                logger.error(
                                    "Password reset email backend did not accept a message for user id %s",
                                    user.pk,
                                )
                            challenge.invalidated_at = now
                            challenge.code_hash = ""
                            challenge.save(
                                update_fields=["invalidated_at", "code_hash"]
                            )
                            if active_challenge is not None:
                                request.session[PASSWORD_RESET_CHALLENGE_SESSION_KEY] = (
                                    active_challenge.pk
                                )
                    elif active_challenge is not None:
                        request.session[PASSWORD_RESET_CHALLENGE_SESSION_KEY] = (
                            active_challenge.pk
                        )

        return redirect("password_reset_done")
    return render(request, "registration/password_reset_form.html", {"form": form})


def _session_password_reset_challenge(request, *, for_update=False):
    challenge_id = request.session.get(PASSWORD_RESET_CHALLENGE_SESSION_KEY)
    try:
        challenge_id = int(challenge_id)
    except (TypeError, ValueError):
        return None

    challenges = PasswordResetChallenge.objects.select_related("user")
    if for_update:
        challenges = challenges.select_for_update()
    return challenges.filter(
        pk=challenge_id,
        user__is_active=True,
        invalidated_at__isnull=True,
        used_at__isnull=True,
    ).first()


@login_not_required
def password_reset_verify(request):
    form = PasswordResetOTPForm(request.POST or None)
    if request.method == "POST":
        success = False
        now = timezone.now()
        with transaction.atomic():
            challenge = _session_password_reset_challenge(request, for_update=True)
            if challenge is None:
                form.add_error(None, "This code is invalid, expired, or already used.")
            elif challenge.expires_at <= now:
                challenge.invalidated_at = now
                challenge.code_hash = ""
                challenge.save(update_fields=["invalidated_at", "code_hash"])
                request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
                form.add_error(None, "This code is invalid, expired, or already used.")
            elif challenge.attempts >= settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS:
                challenge.invalidated_at = now
                challenge.code_hash = ""
                challenge.save(update_fields=["invalidated_at", "code_hash"])
                request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
                form.add_error(None, "Too many attempts. Request a new verification code.")
            elif challenge.verified_at is not None:
                success = True
            else:
                form_is_valid = form.is_valid()
                submitted_code = form.cleaned_data.get("code", "") if form_is_valid else ""
                challenge.attempts += 1
                if (
                    form_is_valid
                    and re.fullmatch(r"[0-9]{6}", submitted_code)
                    and check_password(submitted_code, challenge.code_hash)
                ):
                    challenge.verified_at = now
                    success = True
                    challenge.save(update_fields=["attempts", "verified_at"])
                else:
                    if challenge.attempts >= settings.PASSWORD_RESET_OTP_MAX_ATTEMPTS:
                        challenge.invalidated_at = now
                        challenge.code_hash = ""
                        request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
                    challenge.save(
                        update_fields=["attempts", "invalidated_at", "code_hash"]
                    )
                    if challenge.invalidated_at is not None:
                        form.add_error(
                            None,
                            "Too many attempts. Request a new verification code.",
                        )
                    else:
                        form.add_error(None, "That verification code is incorrect.")

        if success:
            return redirect("password_reset_confirm")

    elif (
        (challenge := _session_password_reset_challenge(request)) is not None
        and challenge.expires_at > timezone.now()
        and challenge.verified_at is not None
    ):
        return redirect("password_reset_confirm")

    return render(
        request,
        "registration/password_reset_done.html",
        {
            "form": form,
            "otp_timeout_minutes": (
                settings.PASSWORD_RESET_OTP_TIMEOUT + 59
            )
            // 60,
        },
    )


@login_not_required
def password_reset_confirm(request):
    now = timezone.now()
    with transaction.atomic():
        challenge = _session_password_reset_challenge(request, for_update=True)
        if (
            challenge is None
            or challenge.verified_at is None
            or challenge.expires_at <= now
        ):
            request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
            messages.error(request, "Your reset session expired. Request a new verification code.")
            return redirect("password_reset")

        form = SetPasswordForm(challenge.user, request.POST or None)
        if request.method == "POST" and form.is_valid():
            challenge.user.set_password(form.cleaned_data["new_password1"])
            challenge.user.save(update_fields=["password"])
            PasswordResetChallenge.objects.filter(
                user=challenge.user,
                used_at__isnull=True,
                invalidated_at__isnull=True,
            ).update(invalidated_at=now, code_hash="")
            challenge.used_at = now
            challenge.invalidated_at = now
            challenge.code_hash = ""
            challenge.save(update_fields=["used_at", "invalidated_at", "code_hash"])
            request.session.pop(PASSWORD_RESET_CHALLENGE_SESSION_KEY, None)
            return redirect("password_reset_complete")

    return render(
        request,
        "registration/password_reset_confirm.html",
        {"form": form},
    )


@login_not_required
def password_reset_complete(request):
    return render(request, "registration/password_reset_complete.html")
