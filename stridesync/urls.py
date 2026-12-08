from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path('django-admin/', admin.site.urls),
    path('', include('accounts.urls')),
    path('steps/', include('steps.urls')),
    path('challenges/', include('challenges.urls')),
]

# Serve uploaded profile photos locally (also with DEBUG=False, for demos).
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

# Custom error pages (used when DEBUG=False).
handler400 = 'stridesync.views.bad_request'
handler403 = 'stridesync.views.permission_denied'
handler404 = 'stridesync.views.page_not_found'
handler500 = 'stridesync.views.server_error'
