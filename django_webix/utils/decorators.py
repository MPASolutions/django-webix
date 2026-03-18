from collections.abc import Callable
from functools import wraps

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render


def script_login_required(
    view: Callable[..., HttpResponse], login_url: str | None = None
) -> Callable[..., HttpResponse]:
    @wraps(view)
    def wrapper(request: HttpRequest, *args: str, **kwargs: str) -> HttpResponse:
        if not request.user.is_authenticated:
            return render(
                request, "django_webix/redirect_to_login.js", context={"login_url": login_url or settings.LOGIN_URL}
            )
        return view(request, *args, **kwargs)

    return wrapper
