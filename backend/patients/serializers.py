"""Patient serializers.

Developed by: Manisha Gaire
"""

from accounts.serializers import UserSerializer
from doctors.models import Doctor
from doctors.serializers import DoctorPublicSerializer
from rest_framework import serializers

from .models import Patient


class PatientSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    name = serializers.CharField(read_only=True)
    assigned_doctor = DoctorPublicSerializer(read_only=True)
    assigned_doctor_id = serializers.PrimaryKeyRelatedField(
        queryset=Doctor.objects.filter(is_approved=True),
        source="assigned_doctor",
        write_only=True,
        required=False,
        allow_null=True,
    )
    days_admitted = serializers.IntegerField(read_only=True)

    class Meta:
        model = Patient
        fields = (
            "id",
            "user",
            "name",
            "profile_pic",
            "address",
            "mobile",
            "symptoms",
            "assigned_doctor",
            "assigned_doctor_id",
            "admit_date",
            "discharge_date",
            "days_admitted",
            "is_approved",
            "is_discharged",
            "created_at",
        )
        read_only_fields = (
            "id",
            "user",
            "admit_date",
            "discharge_date",
            "is_discharged",
            "created_at",
        )
