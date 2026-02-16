"""
Root URL configuration.

- `mailings` provides the home page and all mailing-related pages.
- `users` provides auth/registration/profile pages.
"""

from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("users/", include(("users.urls", "users"), namespace="users")),
    path("", include(("mailings.urls", "mailings"), namespace="mailings")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
