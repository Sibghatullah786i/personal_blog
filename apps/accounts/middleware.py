from django.conf import settings
from django.contrib.auth import logout
from django.utils import timezone


LOGIN_TIME_SESSION_KEY = "_login_at"


class LoginSessionTimeoutMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            login_time = request.session.get(LOGIN_TIME_SESSION_KEY)
            if login_time is None:
                request.session[LOGIN_TIME_SESSION_KEY] = timezone.now().timestamp()
            else:
                try:
                    expired = (
                        timezone.now().timestamp() - float(login_time)
                        >= settings.LOGIN_SESSION_MAX_AGE
                    )
                except (TypeError, ValueError):
                    expired = True
                if expired:
                    logout(request)

        return self.get_response(request)
