"""Custom error views. They never show tracebacks or internal details."""

from django.shortcuts import render
from django.template import loader
from django.http import HttpResponseServerError


def bad_request(request, exception=None):
    return render(request, '400.html', status=400)


def permission_denied(request, exception=None):
    return render(request, '403.html', status=403)


def page_not_found(request, exception=None):
    return render(request, '404.html', status=404)


def server_error(request):
    # Render without request context: the error may have come from the database
    # or a context processor, so this page must not depend on either.
    return HttpResponseServerError(loader.get_template('500.html').render())


def csrf_failure(request, reason=''):
    return render(request, '403_csrf.html', status=403)
