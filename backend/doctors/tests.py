"""Tests for the doctor roster: visibility, redaction and approval control.

Developed by: Manisha Gaire
"""

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from doctors.models import Department, Doctor


class DoctorRosterTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        self.approved = self._make_doctor(
            "sana", "Sana", Department.CARDIOLOGY, approved=True
        )
        self.pending = self._make_doctor(
            "bikash", "Bikash", Department.NEUROLOGY, approved=False
        )
        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )

    def _make_doctor(self, username, first_name, department, *, approved):
        user = User.objects.create_user(
            username=username,
            email=f"{username}@x.com",
            password="x",
            first_name=first_name,
            last_name="Rai",
            role=Role.DOCTOR,
        )
        return Doctor.objects.create(
            user=user,
            department=department,
            address="12 Clinic Rd",
            mobile="9800000000",
            consultation_fee="500.00",
            is_approved=approved,
        )

    def test_patient_sees_only_approved_doctors(self):
        """A pending doctor is not a bookable doctor, so patients never see one."""
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("doctor-list"))
        self.assertEqual([r["id"] for r in response.data["results"]], [self.approved.id])

    def test_patient_view_redacts_contact_details(self):
        self.client.force_authenticate(self.patient_user)
        record = self.client.get(reverse("doctor-list")).data["results"][0]
        self.assertNotIn("address", record)
        self.assertNotIn("mobile", record)
        self.assertNotIn("user", record)
        self.assertEqual(record["department_display"], "Cardiologist")

    def test_admin_sees_pending_doctors_with_full_detail(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("doctor-list"))
        self.assertEqual(response.data["count"], 2)
        self.assertIn("mobile", response.data["results"][0])

    def test_pending_doctor_is_hidden_from_patients_by_id(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("doctor-detail", args=[self.pending.id]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_roster_requires_authentication(self):
        self.assertEqual(
            self.client.get(reverse("doctor-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_filters_narrow_the_roster(self):
        self.client.force_authenticate(self.admin)
        list_url = reverse("doctor-list")

        by_department = self.client.get(list_url, {"department": Department.NEUROLOGY})
        self.assertEqual(
            [r["id"] for r in by_department.data["results"]], [self.pending.id]
        )

        by_approval = self.client.get(list_url, {"approved": "false"})
        self.assertEqual(
            [r["id"] for r in by_approval.data["results"]], [self.pending.id]
        )

        by_name = self.client.get(list_url, {"search": "san"})
        self.assertEqual([r["id"] for r in by_name.data["results"]], [self.approved.id])

    def test_departments_endpoint_lists_every_choice(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("doctor-departments"))
        self.assertEqual(len(response.data), len(Department.choices))
        self.assertIn(
            {"value": "PEDIATRICS", "label": "Pediatrician"}, response.data
        )

    def test_patient_count_is_annotated(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("doctor-detail", args=[self.approved.id]))
        self.assertEqual(response.data["patient_count"], 0)


class DoctorApprovalTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        self.doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x", role=Role.DOCTOR
        )
        self.doctor = Doctor.objects.create(user=self.doctor_user, is_approved=False)
        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )

    def test_admin_approves_a_doctor(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(reverse("doctor-approve", args=[self.doctor.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.doctor.refresh_from_db()
        self.assertTrue(self.doctor.is_approved)

    def test_doctor_cannot_approve_themselves(self):
        """Otherwise the approval gate is decoration — a doctor walks through it."""
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(reverse("doctor-approve", args=[self.doctor.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.doctor.refresh_from_db()
        self.assertFalse(self.doctor.is_approved)

    def test_patient_cannot_approve_a_doctor(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(reverse("doctor-approve", args=[self.doctor.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_reject_removes_the_profile_and_its_login(self):
        """A rejected doctor must not keep a usable account."""
        self.client.force_authenticate(self.admin)
        response = self.client.post(reverse("doctor-reject", args=[self.doctor.id]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Doctor.objects.filter(id=self.doctor.id).exists())
        self.assertFalse(User.objects.filter(id=self.doctor_user.id).exists())

    def test_patient_cannot_create_a_doctor(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(reverse("doctor-list"), {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_only_admins_may_edit_a_doctor_record(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.patch(
            reverse("doctor-detail", args=[self.doctor.id]), {"consultation_fee": "1.00"}
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
