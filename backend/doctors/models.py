"""Doctor profiles and departments.

Developed by: Manisha Gaire
"""

from django.conf import settings
from django.db import models


class Department(models.TextChoices):
    CARDIOLOGY = "CARDIOLOGY", "Cardiologist"
    DERMATOLOGY = "DERMATOLOGY", "Dermatologist"
    EMERGENCY = "EMERGENCY", "Emergency Medicine Specialist"
    IMMUNOLOGY = "IMMUNOLOGY", "Allergist / Immunologist"
    ANESTHESIOLOGY = "ANESTHESIOLOGY", "Anesthesiologist"
    SURGERY = "SURGERY", "Colon and Rectal Surgeon"
    NEUROLOGY = "NEUROLOGY", "Neurologist"
    PEDIATRICS = "PEDIATRICS", "Pediatrician"


class Doctor(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="doctor_profile",
    )
    profile_pic = models.ImageField(
        upload_to="profile_pic/doctors/", null=True, blank=True
    )
    address = models.CharField(max_length=200, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    department = models.CharField(
        max_length=30, choices=Department.choices, default=Department.CARDIOLOGY
    )
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_approved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["department", "is_approved"])]

    def __str__(self):
        return f"Dr. {self.user.full_name} — {self.get_department_display()}"

    @property
    def name(self):
        return self.user.full_name
