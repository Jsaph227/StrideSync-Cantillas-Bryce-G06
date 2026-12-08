from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """
    Allow a view only for logged-in users whose role is in `roles`.

    Logged-out users are sent to the login page (via @login_required).
    Logged-in users with the wrong role get a 403 page, so typing another
    role's URL never opens it.
    """
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def _wrapped(request, *args, **kwargs):
            if request.user.role not in roles:
                raise PermissionDenied('You do not have access to this page.')
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator


def admin_required(view_func):
    from .models import User
    return role_required(User.Role.ADMIN)(view_func)


def member_required(view_func):
    from .models import User
    return role_required(User.Role.MEMBER)(view_func)
