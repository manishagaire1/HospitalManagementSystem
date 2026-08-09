"""Doctor serializers.

Developed by: Manisha Gaire
"""

from accounts.serializers import UserSerializer
from rest_framework import serializers

from .models import Availability, Doctor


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


class AvailabilitySerializer(serializers.ModelSerializer):
    weekday_display = serializers.CharField(source="get_weekday_display", read_only=True)

    class Meta:
        model = Availability
        fields = (
            "id",
            "weekday",
            "weekday_display",
            "start_time",
            "end_time",
            "slot_minutes",
        )
        read_only_fields = ("id",)

    def validate(self, attrs):
        start = attrs.get("start_time")
        end = attrs.get("end_time")
        if start and end and end <= start:
            raise serializers.ValidationError(
                {"end_time": "A window must end after it starts."}
            )
        if attrs.get("slot_minutes", 30) < 5:
            raise serializers.ValidationError(
                {"slot_minutes": "Slots shorter than five minutes are not useful."}
            )
        return attrs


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
