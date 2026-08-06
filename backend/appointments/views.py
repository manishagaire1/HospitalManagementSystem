"""Appointment endpoints.

Developed by: Manisha Gaire
"""

from accounts.permissions import IsAdmin, IsApproved
from drf_spectacular.utils import extend_schema
from patients.models import Patient
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import Appointment, AppointmentStatus
from .serializers import AppointmentSerializer


@extend_schema(tags=["appointments"])
class AppointmentViewSet(viewsets.ModelViewSet):
    queryset = Appointment.objects.select_related(
        "patient__user", "doctor__user"
    )
    serializer_class = AppointmentSerializer
    permission_classes = [IsApproved]

    def get_queryset(self):
        qs = self.queryset
        user = self.request.user

        if user.is_admin_role:
            pass
        elif user.is_doctor_role:
            qs = qs.filter(doctor__user=user)
        else:
            qs = qs.filter(patient__user=user)

        if status_filter := self.request.query_params.get("status"):
            qs = qs.filter(status=status_filter.upper())
        return qs

    def perform_create(self, serializer):
        """Bind the appointment to the right patient.

        A patient booking for themselves may not name a different patient —
        the patient is taken from their own token, not from the request body.
        Admins book on anyone's behalf and must supply `patient_id`.
        """
        user = self.request.user

        if user.is_patient_role:
            patient = Patient.objects.filter(user=user, is_approved=True).first()
            if patient is None:
                raise PermissionDenied("Your patient account is not approved yet.")
            serializer.save(patient=patient, status=AppointmentStatus.PENDING)
        elif user.is_admin_role:
            if "patient" not in serializer.validated_data:
                raise ValidationError({"patient_id": "This field is required for admins."})
            serializer.save(status=AppointmentStatus.APPROVED)
        else:
            raise PermissionDenied("Doctors cannot create appointments.")

    def _set_status(self, request, new_status):
        appointment = self.get_object()
        appointment.status = new_status
        appointment.save(update_fields=["status", "updated_at"])
        return Response(self.get_serializer(appointment).data)

    @extend_schema(tags=["appointments"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def approve(self, request, pk=None):
        return self._set_status(request, AppointmentStatus.APPROVED)

    @extend_schema(tags=["appointments"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def reject(self, request, pk=None):
        return self._set_status(request, AppointmentStatus.REJECTED)

    @extend_schema(tags=["appointments"])
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Marking an appointment done is the treating doctor's call."""
        appointment = self.get_object()
        user = request.user
        if not (user.is_admin_role or appointment.doctor.user_id == user.id):
            raise PermissionDenied("Only the assigned doctor may complete this appointment.")
        return self._set_status(request, AppointmentStatus.COMPLETED)

    @extend_schema(tags=["appointments"])
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """A patient may withdraw their own booking; an admin may cancel any."""
        appointment = self.get_object()
        user = request.user
        if not (user.is_admin_role or appointment.patient.user_id == user.id):
            raise PermissionDenied("You may only cancel your own appointments.")
        if appointment.status == AppointmentStatus.COMPLETED:
            return Response(
                {"detail": "A completed appointment cannot be cancelled."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return self._set_status(request, AppointmentStatus.CANCELLED)
