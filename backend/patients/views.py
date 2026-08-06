"""Patient endpoints.

Developed by: Manisha Gaire
"""

from accounts.permissions import IsAdmin
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Patient
from .serializers import PatientSerializer


@extend_schema(tags=["patients"])
class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.select_related("user", "assigned_doctor__user")
    serializer_class = PatientSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "me"):
            return super().get_permissions()
        return [IsAdmin()]

    def get_queryset(self):
        """Scope the visible rows to what the caller's role justifies.

        This is the main authorisation boundary in the app: a patient sees only
        their own row, a doctor sees only patients assigned to them, and an
        admin sees everything. Upstream leaked the full patient list to every
        logged-in doctor regardless of assignment.
        """
        qs = self.queryset
        user = self.request.user

        if user.is_admin_role:
            pass
        elif user.is_doctor_role:
            qs = qs.filter(assigned_doctor__user=user)
        else:
            qs = qs.filter(user=user)

        if (approved := self.request.query_params.get("approved")) is not None:
            qs = qs.filter(is_approved=approved.lower() in {"1", "true", "yes"})
        if (discharged := self.request.query_params.get("discharged")) is not None:
            qs = qs.filter(is_discharged=discharged.lower() in {"1", "true", "yes"})
        return qs

    @extend_schema(tags=["patients"])
    @action(detail=False, methods=["get"])
    def me(self, request):
        patient = Patient.objects.filter(user=request.user).first()
        if patient is None:
            return Response(
                {"detail": "No patient profile for this account."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(self.get_serializer(patient).data)

    @extend_schema(tags=["patients"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def approve(self, request, pk=None):
        patient = self.get_object()
        patient.is_approved = True
        patient.save(update_fields=["is_approved"])
        return Response(self.get_serializer(patient).data)

    @extend_schema(tags=["patients"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def reject(self, request, pk=None):
        patient = self.get_object()
        user = patient.user
        patient.delete()
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
