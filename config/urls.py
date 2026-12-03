"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth import views as auth_views
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.static import serve
from apps.accounts import views as account_views
from apps.blog.feeds import LatestPostsAtomFeed, LatestPostsFeed
from apps.blog.sitemaps import PostSitemap
from apps.core import views as core_views

sitemaps = {"posts": PostSitemap}

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", core_views.home, name="home"),
    path("about/", core_views.about, name="about"),
    path("contact/", core_views.contact, name="contact"),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path(
        "accounts/password-reset/",
        account_views.password_reset_request,
        name="password_reset",
    ),
    path(
        "accounts/password-reset/verify/",
        account_views.password_reset_verify,
        name="password_reset_done",
    ),
    path(
        "accounts/password-reset/reset/",
        account_views.password_reset_confirm,
        name="password_reset_confirm",
    ),
    path(
        "accounts/password-reset/complete/",
        account_views.password_reset_complete,
        name="password_reset_complete",
    ),
    path("accounts/", include("apps.accounts.urls")),
    path("analytics/", include("apps.analytics.urls")),
    path("blog/", include("apps.blog.urls")),
    path("comments/", include("apps.comments.urls")),
    path("subscriptions/", include("apps.subscription.urls")),
    path("feed/rss/", login_not_required(LatestPostsFeed()), name="rss_feed"),
    path("feed/atom/", login_not_required(LatestPostsAtomFeed()), name="atom_feed"),
    path(
        "sitemap.xml",
        login_not_required(sitemap),
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
    path("ckeditor5/", include("django_ckeditor_5.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
        view=login_not_required(serve),
    )
