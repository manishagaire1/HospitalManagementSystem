"""API routing.

Developed by: Manisha Gaire

Every route below is under /api/. The server renders no HTML for the
application itself — the browser client is a separate deployable that talks to
these endpoints over HTTP. The only rendered template is the PDF invoice.
"""

from accounts.views import (
    AdminDashboardView,
    ChangePasswordView,
    LoginView,
    MeView,
    RegisterView,
)
from appointments.views import AppointmentViewSet
from billing.views import DischargePatientView, DischargeRecordViewSet, InvoicePDFView
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from doctors.views import DoctorViewSet
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from patients.views import PatientViewSet
from records.views import MedicalRecordViewSet
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView, TokenVerifyView

router = DefaultRouter()
router.register("doctors", DoctorViewSet, basename="doctor")
router.register("patients", PatientViewSet, basename="patient")
router.register("appointments", AppointmentViewSet, basename="appointment")
router.register("records", MedicalRecordViewSet, basename="record")
router.register("discharges", DischargeRecordViewSet, basename="discharge")

auth_patterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("verify/", TokenVerifyView.as_view(), name="token-verify"),
    path("me/", MeView.as_view(), name="me"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]

api_patterns = [
    path("auth/", include((auth_patterns, "auth"))),
    path("dashboard/admin/", AdminDashboardView.as_view(), name="admin-dashboard"),
    path("patients/<int:pk>/discharge/", DischargePatientView.as_view(), name="discharge-patient"),
    path("invoices/<int:pk>/pdf/", InvoicePDFView.as_view(), name="invoice-pdf"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/", include(api_patterns)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
