"""User and role definitions.

Developed by: Manisha Gaire

The upstream project derived a user's role from Django auth Groups, which meant
every permission check ran an extra query and roles could silently overlap. Here
the role is a column on the user row: one source of truth, no join.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    ADMIN = "ADMIN", "Administrator"
    DOCTOR = "DOCTOR", "Doctor"
    PATIENT = "PATIENT", "Patient"


class User(AbstractUser):
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.PATIENT)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def full_name(self):
        return self.get_full_name() or self.username

    @property
    def is_admin_role(self):
        return self.role == Role.ADMIN or self.is_superuser

    @property
    def is_doctor_role(self):
        return self.role == Role.DOCTOR

    @property
    def is_patient_role(self):
        return self.role == Role.PATIENT

    @property
    def is_approved(self):
        """Whether this user may use the system beyond the waiting screen.

        Admins need no approval. Doctors and patients are gated on the approval
        flag of their profile; a user with the role but no profile row yet is
        treated as not approved rather than crashing.
        """
        if self.is_admin_role:
            return True
        profile = getattr(self, "doctor_profile", None) or getattr(
            self, "patient_profile", None
        )
        return bool(profile and profile.is_approved)
