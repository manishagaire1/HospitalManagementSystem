"""Medical record endpoints.

Developed by: Manisha Gaire
"""

from accounts.permissions import IsApproved
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from .models import MedicalRecord
from .serializers import MedicalRecordSerializer


@extend_schema(tags=["records"])
class MedicalRecordViewSet(viewsets.ModelViewSet):
    queryset = MedicalRecord.objects.select_related(
        "patient__user", "doctor__user", "appointment"
    ).prefetch_related("prescriptions")
    serializer_class = MedicalRecordSerializer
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

        if patient_id := self.request.query_params.get("patient"):
            qs = qs.filter(patient_id=patient_id)
        return qs

    def perform_create(self, serializer):
        """Only the doctor who held the consultation may write it up.

        A patient must never author their own diagnosis, and one doctor must not
        write into another's consultation.
        """
        user = self.request.user
        appointment = serializer.validated_data["appointment"]

        if user.is_patient_role:
            raise PermissionDenied("Only a doctor may write a medical record.")
        if not user.is_admin_role and appointment.doctor.user_id != user.id:
            raise PermissionDenied(
                "You may only write up your own consultations."
            )
        serializer.save(created_by=user)

    def perform_update(self, serializer):
        user = self.request.user
        if not user.is_admin_role and serializer.instance.doctor.user_id != user.id:
            raise PermissionDenied("You may only edit records you wrote.")
        serializer.save()

    def perform_destroy(self, instance):
        # A clinical record is not the treating doctor's to erase.
        if not self.request.user.is_admin_role:
            raise PermissionDenied("Only an administrator may delete a record.")
        instance.delete()
