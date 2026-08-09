"""Consultation outcomes: what the doctor found, and what they prescribed.

Developed by: Manisha Gaire

An appointment says a consultation was *scheduled*. Nothing in the system said
what came out of it, so a completed appointment left no clinical trace. A record
is that trace, and it hangs off the appointment one-to-one — a consultation
produces exactly one write-up.
"""

from appointments.models import Appointment
from django.conf import settings
from django.db import models
from doctors.models import Doctor
from patients.models import Patient


class MedicalRecord(models.Model):
    appointment = models.OneToOneField(
        Appointment, on_delete=models.CASCADE, related_name="record"
    )
    # Copied from the appointment so a record survives as a patient's history
    # even if the appointment row is later reshaped, and so the common query
    # ("everything for this patient") needs no join through appointments.
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="medical_records"
    )
    doctor = models.ForeignKey(
        Doctor, on_delete=models.SET_NULL, null=True, related_name="medical_records"
    )
    diagnosis = models.CharField(max_length=200)
    notes = models.TextField(max_length=2000, blank=True)
    follow_up_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["patient", "-created_at"])]

    def __str__(self):
        return f"{self.patient.name} — {self.diagnosis}"


class Prescription(models.Model):
    """One prescribed medicine. A record has as many as the doctor writes."""

    record = models.ForeignKey(
        MedicalRecord, on_delete=models.CASCADE, related_name="prescriptions"
    )
    medicine = models.CharField(max_length=120)
    dosage = models.CharField(max_length=60, blank=True)
    frequency = models.CharField(max_length=60, blank=True)
    duration_days = models.PositiveIntegerField(null=True, blank=True)
    instructions = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.medicine} {self.dosage}".strip()
