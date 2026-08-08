"""Tests for patient record scoping.

Developed by: Manisha Gaire
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from doctors.models import Doctor
from patients.models import Patient


class RecordScopingTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        self.doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x",
            first_name="Sana", last_name="T", role=Role.DOCTOR,
        )
        self.doctor = Doctor.objects.create(
            user=self.doctor_user, is_approved=True, address="Clinic Rd", mobile="98000"
        )

        self.mine_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )
        self.mine = Patient.objects.create(
            user=self.mine_user, symptoms="Cough",
            assigned_doctor=self.doctor, is_approved=True,
        )
        self.theirs_user = User.objects.create_user(
            username="ram", email="ram@x.com", password="x", role=Role.PATIENT
        )
        self.theirs = Patient.objects.create(
            user=self.theirs_user, symptoms="Fever", is_approved=True
        )

    def test_patient_sees_only_themselves(self):
        self.client.force_authenticate(self.mine_user)
        response = self.client.get(reverse("patient-list"))
        self.assertEqual([r["id"] for r in response.data["results"]], [self.mine.id])

    def test_doctor_sees_only_assigned_patients(self):
        """Upstream showed every patient to every logged-in doctor."""
        self.client.force_authenticate(self.doctor_user)
        response = self.client.get(reverse("patient-list"))
        self.assertEqual([r["id"] for r in response.data["results"]], [self.mine.id])

    def test_admin_sees_all(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse("patient-list")).data["count"], 2)

    def test_patient_cannot_read_another_record(self):
        self.client.force_authenticate(self.mine_user)
        response = self.client.get(reverse("patient-detail", args=[self.theirs.id]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_patient_cannot_approve_themselves(self):
        self.mine.is_approved = False
        self.mine.save()
        self.client.force_authenticate(self.mine_user)
        response = self.client.post(reverse("patient-approve", args=[self.mine.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.mine.refresh_from_db()
        self.assertFalse(self.mine.is_approved)

    def test_me_returns_own_profile(self):
        self.client.force_authenticate(self.mine_user)
        response = self.client.get(reverse("patient-me"))
        self.assertEqual(response.data["id"], self.mine.id)
