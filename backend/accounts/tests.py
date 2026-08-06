"""Tests for authentication and role boundaries.

Developed by: Manisha Gaire
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from doctors.models import Doctor
from patients.models import Patient


class RegistrationTests(APITestCase):
    url = reverse("auth:register")

    def _payload(self, **overrides):
        payload = {
            "username": "newpatient",
            "email": "new@example.com",
            "first_name": "New",
            "last_name": "Patient",
            "password": "Str0ngPass!2026",
            "password_confirm": "Str0ngPass!2026",
            "role": Role.PATIENT,
            "symptoms": "Headache",
        }
        payload.update(overrides)
        return payload

    def test_patient_registration_creates_profile(self):
        response = self.client.post(self.url, self._payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="newpatient")
        self.assertEqual(user.role, Role.PATIENT)
        self.assertTrue(Patient.objects.filter(user=user).exists())

    def test_new_accounts_start_unapproved(self):
        self.client.post(self.url, self._payload(), format="json")
        self.assertFalse(User.objects.get(username="newpatient").is_approved)

    def test_mismatched_passwords_rejected(self):
        response = self.client.post(
            self.url, self._payload(password_confirm="Different!2026"), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password_confirm", response.data)

    def test_patient_must_supply_symptoms(self):
        response = self.client.post(self.url, self._payload(symptoms=""), format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("symptoms", response.data)

    def test_cannot_self_register_as_admin(self):
        """The one privilege escalation that would matter most."""
        response = self.client.post(self.url, self._payload(role=Role.ADMIN), format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="newpatient").exists())

    def test_failed_profile_creation_leaves_no_orphan_user(self):
        """Registration is atomic — a bad payload must not leave a half-user."""
        self.client.post(self.url, self._payload(symptoms=""), format="json")
        self.assertFalse(User.objects.filter(username="newpatient").exists())


class LoginTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="asha", email="asha@example.com", password="Str0ngPass!2026",
            first_name="Asha", last_name="Rai", role=Role.PATIENT,
        )
        Patient.objects.create(user=self.user, symptoms="Cough", is_approved=True)

    def test_login_returns_tokens_and_role(self):
        response = self.client.post(
            reverse("auth:login"),
            {"username": "asha", "password": "Str0ngPass!2026"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["role"], Role.PATIENT)
        self.assertTrue(response.data["user"]["is_approved"])

    def test_wrong_password_rejected(self):
        response = self.client.post(
            reverse("auth:login"), {"username": "asha", "password": "wrong"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_me_requires_authentication(self):
        self.assertEqual(
            self.client.get(reverse("auth:me")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class ApprovalStateTests(APITestCase):
    def test_admin_needs_no_approval(self):
        admin = User.objects.create_user(username="a", email="a@x.com", password="x", role=Role.ADMIN)
        self.assertTrue(admin.is_approved)

    def test_doctor_without_profile_is_not_approved(self):
        """A role with no profile row must read as unapproved, not crash."""
        user = User.objects.create_user(username="d", email="d@x.com", password="x", role=Role.DOCTOR)
        self.assertFalse(user.is_approved)

    def test_doctor_approval_follows_profile_flag(self):
        user = User.objects.create_user(username="d2", email="d2@x.com", password="x", role=Role.DOCTOR)
        doctor = Doctor.objects.create(user=user)
        self.assertFalse(user.is_approved)
        doctor.is_approved = True
        doctor.save()
        self.assertTrue(User.objects.get(pk=user.pk).is_approved)


class AdminDashboardTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="manisha", email="m@x.com", password="x", role=Role.ADMIN
        )
        self.patient_user = User.objects.create_user(
            username="p", email="p@x.com", password="x", role=Role.PATIENT
        )
        Patient.objects.create(user=self.patient_user, symptoms="Fever", is_approved=True)

    def test_admin_sees_dashboard(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("admin-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["patients"]["total"], 1)

    def test_patient_forbidden_from_dashboard(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("admin-dashboard"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
