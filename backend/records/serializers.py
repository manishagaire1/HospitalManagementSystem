"""Medical record serializers.

Developed by: Manisha Gaire
"""

from appointments.models import Appointment, AppointmentStatus
from rest_framework import serializers

from .models import MedicalRecord, Prescription


class PrescriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prescription
        fields = (
            "id",
            "medicine",
            "dosage",
            "frequency",
            "duration_days",
            "instructions",
        )
        read_only_fields = ("id",)


class MedicalRecordSerializer(serializers.ModelSerializer):
    prescriptions = PrescriptionSerializer(many=True, required=False)
    patient_name = serializers.CharField(source="patient.name", read_only=True)
    doctor_name = serializers.CharField(source="doctor.name", read_only=True)
    department = serializers.CharField(
        source="doctor.get_department_display", read_only=True
    )
    scheduled_for = serializers.DateTimeField(
        source="appointment.scheduled_for", read_only=True
    )
    appointment_id = serializers.PrimaryKeyRelatedField(
        queryset=Appointment.objects.all(), source="appointment", write_only=True
    )

    class Meta:
        model = MedicalRecord
        fields = (
            "id",
            "appointment_id",
            "patient_name",
            "doctor_name",
            "department",
            "scheduled_for",
            "diagnosis",
            "notes",
            "follow_up_on",
            "prescriptions",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def validate_appointment_id(self, appointment):
        """A record belongs to a consultation that actually took place.

        Writing one against a pending, rejected or cancelled booking would
        assert a visit happened when it did not.
        """
        if appointment.status not in (
            AppointmentStatus.APPROVED,
            AppointmentStatus.COMPLETED,
        ):
            raise serializers.ValidationError(
                "Only an approved or completed appointment can be written up."
            )
        if not self.instance and hasattr(appointment, "record"):
            raise serializers.ValidationError(
                "This appointment already has a record; edit that one instead."
            )
        return appointment

    def create(self, validated_data):
        lines = validated_data.pop("prescriptions", [])
        appointment = validated_data["appointment"]
        record = MedicalRecord.objects.create(
            patient=appointment.patient,
            doctor=appointment.doctor,
            **validated_data,
        )
        Prescription.objects.bulk_create(
            Prescription(record=record, **line) for line in lines
        )

        # Writing up a consultation is what makes it finished, so the
        # appointment does not sit "approved" forever after the visit.
        if appointment.status != AppointmentStatus.COMPLETED:
            appointment.status = AppointmentStatus.COMPLETED
            appointment.save(update_fields=["status", "updated_at"])
        return record

    def update(self, instance, validated_data):
        lines = validated_data.pop("prescriptions", None)
        validated_data.pop("appointment", None)  # a record never moves visit
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()

        # Prescriptions are replaced wholesale: the doctor edits the sheet as a
        # unit, and diffing individual lines would be ceremony for no gain.
        if lines is not None:
            instance.prescriptions.all().delete()
            Prescription.objects.bulk_create(
                Prescription(record=instance, **line) for line in lines
            )
        return instance
