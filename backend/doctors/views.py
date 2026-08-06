"""Doctor endpoints.

Developed by: Manisha Gaire
"""

from accounts.permissions import IsAdmin
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Department, Doctor
from .serializers import DoctorPublicSerializer, DoctorSerializer


@extend_schema(tags=["doctors"])
class DoctorViewSet(viewsets.ModelViewSet):
    # The annotate() adds a GROUP BY, which discards Meta.ordering — so the
    # ordering is restated here to keep pagination deterministic.
    queryset = (
        Doctor.objects.select_related("user")
        .annotate(patient_count=Count("patients"))
        .order_by("-created_at", "id")
    )
    serializer_class = DoctorSerializer

    def get_permissions(self):
        # Any signed-in user may browse the roster; only admins may change it.
        if self.action in ("list", "retrieve", "departments"):
            return super().get_permissions()
        return [IsAdmin()]

    def get_serializer_class(self):
        # Patients get the redacted view; staff get the full record.
        if self.request.user.is_authenticated and self.request.user.is_patient_role:
            return DoctorPublicSerializer
        return DoctorSerializer

    def get_queryset(self):
        qs = self.queryset
        user = self.request.user

        # Patients only ever see approved doctors.
        if user.is_authenticated and user.is_patient_role:
            qs = qs.filter(is_approved=True)

        if (approved := self.request.query_params.get("approved")) is not None:
            qs = qs.filter(is_approved=approved.lower() in {"1", "true", "yes"})
        if department := self.request.query_params.get("department"):
            qs = qs.filter(department=department)
        if search := self.request.query_params.get("search"):
            qs = qs.filter(user__first_name__icontains=search) | qs.filter(
                user__last_name__icontains=search
            )
        return qs

    @extend_schema(tags=["doctors"])
    @action(detail=False, methods=["get"])
    def departments(self, request):
        return Response(
            [{"value": value, "label": label} for value, label in Department.choices]
        )

    @extend_schema(tags=["doctors"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def approve(self, request, pk=None):
        doctor = self.get_object()
        doctor.is_approved = True
        doctor.save(update_fields=["is_approved"])
        return Response(DoctorSerializer(doctor).data)

    @extend_schema(tags=["doctors"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def reject(self, request, pk=None):
        doctor = self.get_object()
        user = doctor.user
        doctor.delete()
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
