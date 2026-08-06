"""Patient profiles.

Developed by: Manisha Gaire

Upstream stored the assigned doctor as a bare integer column, so a deleted
doctor left patients pointing at nothing and every lookup was a manual query.
This uses a real foreign key.
"""

from django.conf import settings
from django.db import models

from doctors.models import Doctor


class Patient(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="patient_profile",
    )
    profile_pic = models.ImageField(
        upload_to="profile_pic/patients/", null=True, blank=True
    )
    address = models.CharField(max_length=200, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    symptoms = models.TextField(max_length=500)
    assigned_doctor = models.ForeignKey(
        Doctor,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="patients",
    )
    admit_date = models.DateField(auto_now_add=True)
    discharge_date = models.DateField(null=True, blank=True)
    is_approved = models.BooleanField(default=False)
    is_discharged = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["is_approved", "is_discharged"])]

    def __str__(self):
        return f"{self.user.full_name} — {self.symptoms[:40]}"

    @property
    def name(self):
        return self.user.full_name

    @property
    def days_admitted(self):
        """Nights billed, counted from admission to discharge (or today)."""
        from datetime import date

        end = self.discharge_date or date.today()
        return max((end - self.admit_date).days, 0)
