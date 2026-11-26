from django.contrib import admin
from django.urls import include, path

from accounts.admin_views import admin_tables_dashboard


urlpatterns = [
    path("admin/", admin.site.urls),
    path("admin-tables/", admin_tables_dashboard, name="admin-tables-dashboard"),

    # DevFlow API
    path("api/accounts/", include("accounts.urls")),
]
