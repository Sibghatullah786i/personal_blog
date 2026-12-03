from pathlib import Path
import environ
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
if ENV_FILE.is_file():
    environ.Env.read_env(ENV_FILE)
env = environ.Env()

DEBUG = env.bool("DJANGO_DEBUG", default=False)
SECRET_KEY = env.str("DJANGO_SECRET_KEY", default=None)
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DEBUG is disabled.")
    SECRET_KEY = "local-development-only-key-set-DJANGO_SECRET_KEY-before-deploying-7b6afc"
if not DEBUG and SECRET_KEY.startswith(("local-development-only-", "replace-with-")):
    raise ImproperlyConfigured("Replace the example DJANGO_SECRET_KEY before deployment.")
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    "apps.accounts.apps.AccountsConfig",
    "apps.analytics.apps.AnalyticsConfig",
    "apps.blog.apps.BlogConfig",
    "apps.core.apps.CoreConfig",
    "apps.comments.apps.CommentsConfig",
    "apps.subscription.apps.SubscriptionConfig",
    "taggit",
    "django_ckeditor_5",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.accounts.middleware.LoginSessionTimeoutMiddleware",
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.analytics.middleware.VisitorCountMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"

DATABASE_URL = env.str("DATABASE_URL", default="")
if DATABASE_URL:
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "post_list"
LOGOUT_REDIRECT_URL = "home"
LOGIN_SESSION_MAX_AGE = env.int("LOGIN_SESSION_MAX_AGE", default=30 * 60)
if LOGIN_SESSION_MAX_AGE <= 0:
    raise ImproperlyConfigured("LOGIN_SESSION_MAX_AGE must be a positive number of seconds.")
SESSION_COOKIE_AGE = LOGIN_SESSION_MAX_AGE
PASSWORD_RESET_OTP_TIMEOUT = env.int("PASSWORD_RESET_OTP_TIMEOUT", default=10 * 60)
if not 5 * 60 <= PASSWORD_RESET_OTP_TIMEOUT <= 10 * 60:
    raise ImproperlyConfigured("PASSWORD_RESET_OTP_TIMEOUT must be between 300 and 600 seconds.")
PASSWORD_RESET_OTP_MAX_ATTEMPTS = env.int("PASSWORD_RESET_OTP_MAX_ATTEMPTS", default=5)
PASSWORD_RESET_MAX_REQUESTS = env.int("PASSWORD_RESET_MAX_REQUESTS", default=3)
PASSWORD_RESET_RATE_WINDOW = env.int("PASSWORD_RESET_RATE_WINDOW", default=60 * 60)
PASSWORD_RESET_RESEND_COOLDOWN = env.int("PASSWORD_RESET_RESEND_COOLDOWN", default=60)
REGISTRATION_OTP_TIMEOUT = env.int("REGISTRATION_OTP_TIMEOUT", default=10 * 60)
REGISTRATION_OTP_MAX_ATTEMPTS = env.int("REGISTRATION_OTP_MAX_ATTEMPTS", default=5)
REGISTRATION_OTP_MAX_REQUESTS = env.int("REGISTRATION_OTP_MAX_REQUESTS", default=3)
REGISTRATION_OTP_RATE_WINDOW = env.int("REGISTRATION_OTP_RATE_WINDOW", default=60 * 60)
REGISTRATION_OTP_RESEND_COOLDOWN = env.int(
    "REGISTRATION_OTP_RESEND_COOLDOWN", default=60
)
if min(
    PASSWORD_RESET_OTP_TIMEOUT,
    PASSWORD_RESET_OTP_MAX_ATTEMPTS,
    PASSWORD_RESET_MAX_REQUESTS,
    PASSWORD_RESET_RATE_WINDOW,
    PASSWORD_RESET_RESEND_COOLDOWN,
    REGISTRATION_OTP_TIMEOUT,
    REGISTRATION_OTP_MAX_ATTEMPTS,
    REGISTRATION_OTP_MAX_REQUESTS,
    REGISTRATION_OTP_RATE_WINDOW,
    REGISTRATION_OTP_RESEND_COOLDOWN,
) <= 0:
    raise ImproperlyConfigured("OTP timeout and rate-limit settings must be positive.")
if not 5 * 60 <= REGISTRATION_OTP_TIMEOUT <= 10 * 60:
    raise ImproperlyConfigured("REGISTRATION_OTP_TIMEOUT must be between 300 and 600 seconds.")

TAGGIT_CASE_INSENSITIVE = True
EMAIL_BACKEND = env.str(
    "EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = env.str("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env.str("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env.str("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
EMAIL_USE_SSL = env.bool("EMAIL_USE_SSL", default=False)
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured("Use either EMAIL_USE_TLS or EMAIL_USE_SSL, not both.")
DEFAULT_FROM_EMAIL = env.str("DEFAULT_FROM_EMAIL", default="blog@example.com")
BLOG_BASE_URL = env.str("BLOG_BASE_URL", default="http://localhost:8000").rstrip("/")
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=not DEBUG)
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=31536000 if not DEBUG else 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG

CKEDITOR_5_CONFIGS = {
    "default": {
        "toolbar": [
            "heading",
            "|",
            "bold",
            "italic",
            "link",
            "bulletedList",
            "numberedList",
            "blockQuote",
            "undo",
            "redo",
        ],
    }
}
