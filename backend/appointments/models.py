"""Appointments between patients and doctors.

Developed by: Manisha Gaire

Upstream duplicated patient and doctor *names* onto every appointment row and
used `auto_now_add` for the appointment date, so an appointment could only ever
be "today". Both are fixed here: real foreign keys, and a caller-supplied date.
"""

from django.db import models

from doctors.models import Doctor
from patients.models import Patient


class AppointmentStatus(models.TextChoices):
    PENDING = "PENDING", "Pending approval"
    APPROVED = "APPROVED", "Approved"
    REJECTED = "REJECTED", "Rejected"
    COMPLETED = "COMPLETED", "Completed"
    CANCELLED = "CANCELLED", "Cancelled"


class Appointment(models.Model):
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="appointments"
    )
    doctor = models.ForeignKey(
        Doctor, on_delete=models.CASCADE, related_name="appointments"
    )
    scheduled_for = models.DateTimeField()
    description = models.TextField(max_length=1000, blank=True)
    status = models.CharField(
        max_length=10,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_for"]
        indexes = [
            models.Index(fields=["status", "scheduled_for"]),
            models.Index(fields=["doctor", "status"]),
        ]

    def __str__(self):
        return f"{self.patient.name} → {self.doctor.name} on {self.scheduled_for:%Y-%m-%d %H:%M}"
