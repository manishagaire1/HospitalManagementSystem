"""Appointment serializers.

Developed by: Manisha Gaire
"""

from django.utils import timezone
from doctors.models import Doctor
from doctors.scheduling import is_bookable, publishes_availability
from doctors.serializers import DoctorPublicSerializer
from patients.models import Patient
from rest_framework import serializers

from .models import Appointment, AppointmentStatus


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    doctor = DoctorPublicSerializer(read_only=True)
    doctor_id = serializers.PrimaryKeyRelatedField(
        queryset=Doctor.objects.filter(is_approved=True),
        source="doctor",
        write_only=True,
    )
    patient_id = serializers.PrimaryKeyRelatedField(
        queryset=Patient.objects.filter(is_approved=True),
        source="patient",
        write_only=True,
        required=False,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Appointment
        fields = (
            "id",
            "patient",
            "patient_id",
            "patient_name",
            "doctor",
            "doctor_id",
            "scheduled_for",
            "description",
            "status",
            "status_display",
            "created_at",
        )
        read_only_fields = ("id", "patient", "status", "created_at")

    def validate_scheduled_for(self, value):
        if value < timezone.now():
            raise serializers.ValidationError(
                "Appointments cannot be booked in the past."
            )
        return value

    def validate(self, attrs):
        """Reject double-booking a doctor at the same moment.

        Upstream had no such check, so two patients could hold the same slot.
        """
        doctor = attrs.get("doctor")
        scheduled_for = attrs.get("scheduled_for")
        if doctor and scheduled_for:
            clash = Appointment.objects.filter(
                doctor=doctor,
                scheduled_for=scheduled_for,
                status__in=[AppointmentStatus.PENDING, AppointmentStatus.APPROVED],
            )
            if self.instance:
                clash = clash.exclude(pk=self.instance.pk)
            if clash.exists():
                raise serializers.ValidationError(
                    {"scheduled_for": "This doctor already has an appointment at that time."}
                )

            # A doctor who publishes windows is only bookable inside them. One
            # who publishes none keeps the old free-form behaviour, so adding
            # availability did not make every existing doctor unbookable.
            if publishes_availability(doctor) and not is_bookable(doctor, scheduled_for):
                raise serializers.ValidationError(
                    {"scheduled_for": "That time is not one of this doctor's open slots."}
                )
        return attrs
