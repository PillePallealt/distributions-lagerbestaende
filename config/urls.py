from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from partnerportal.forms import PartnerLoginForm

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=PartnerLoginForm,
        ),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("partnerportal.urls")),
]
