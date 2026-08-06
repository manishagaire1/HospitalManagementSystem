"""Doctor serializers.

Developed by: Manisha Gaire
"""

from accounts.serializers import UserSerializer
from rest_framework import serializers

from .models import Doctor


class DoctorSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    name = serializers.CharField(read_only=True)
    department_display = serializers.CharField(
        source="get_department_display", read_only=True
    )
    patient_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Doctor
        fields = (
            "id",
            "user",
            "name",
            "profile_pic",
            "address",
            "mobile",
            "department",
            "department_display",
            "consultation_fee",
            "is_approved",
            "patient_count",
            "created_at",
        )
        read_only_fields = ("id", "user", "created_at")


class DoctorPublicSerializer(serializers.ModelSerializer):
    """What a patient is allowed to see when browsing doctors.

    Deliberately omits address, mobile and approval state — a patient choosing
    a doctor has no business reading their home address.
    """

    name = serializers.CharField(read_only=True)
    department_display = serializers.CharField(
        source="get_department_display", read_only=True
    )

    class Meta:
        model = Doctor
        fields = (
            "id",
            "name",
            "profile_pic",
            "department",
            "department_display",
            "consultation_fee",
        )
