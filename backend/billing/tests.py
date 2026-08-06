"""Tests for discharge, invoicing and invoice access.

Developed by: Manisha Gaire
"""

from datetime import date, timedelta
from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from billing.models import DischargeRecord
from doctors.models import Doctor
from patients.models import Patient


class InvoiceArithmeticTests(APITestCase):
    def test_total_is_room_times_days_plus_extras(self):
        record = DischargeRecord(
            days_spent=3,
            room_charge_per_day=Decimal("1500.00"),
            medicine_cost=Decimal("3200.50"),
            doctor_fee=Decimal("2000.00"),
            other_charge=Decimal("450.00"),
        )
        self.assertEqual(record.room_charge_total, Decimal("4500.00"))
        self.assertEqual(record.total, Decimal("10150.50"))

    def test_cents_are_preserved(self):
        """Upstream stored charges as integers and silently dropped cents."""
        record = DischargeRecord(
            days_spent=1,
            room_charge_per_day=Decimal("0.01"),
            medicine_cost=Decimal("0.02"),
        )
        self.assertEqual(record.total, Decimal("0.03"))


class DischargeTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x",
            first_name="Sana", last_name="Thapa", role=Role.DOCTOR,
        )
        self.doctor = Doctor.objects.create(user=doctor_user, is_approved=True)
        self.doctor_user = doctor_user

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x",
            first_name="Asha", last_name="Rai", role=Role.PATIENT,
        )
        self.patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough", address="Kathmandu",
            mobile="9800000001", assigned_doctor=self.doctor, is_approved=True,
        )
        # Backdate admission so the stay is a realistic length.
        Patient.objects.filter(pk=self.patient.pk).update(
            admit_date=date.today() - timedelta(days=3)
        )
        self.patient.refresh_from_db()

        self.url = reverse("discharge-patient", args=[self.patient.id])
        self.charges = {
            "room_charge_per_day": "1500.00",
            "medicine_cost": "3200.50",
            "doctor_fee": "2000.00",
            "other_charge": "450.00",
        }

    def test_admin_discharges_and_gets_invoice(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(self.url, self.charges, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["days_spent"], 3)
        self.assertEqual(Decimal(response.data["total"]), Decimal("10150.50"))

    def test_discharge_marks_the_patient(self):
        self.client.force_authenticate(self.admin)
        self.client.post(self.url, self.charges, format="json")
        self.patient.refresh_from_db()
        self.assertTrue(self.patient.is_discharged)
        self.assertEqual(self.patient.discharge_date, date.today())

    def test_invoice_snapshots_details(self):
        """The invoice must not change when the patient later edits their profile."""
        self.client.force_authenticate(self.admin)
        self.client.post(self.url, self.charges, format="json")
        self.patient.address = "Somewhere else"
        self.patient.save()
        record = DischargeRecord.objects.get()
        self.assertEqual(record.address, "Kathmandu")
        self.assertEqual(record.doctor_name, "Sana Thapa")

    def test_double_discharge_rejected(self):
        self.client.force_authenticate(self.admin)
        self.client.post(self.url, self.charges, format="json")
        response = self.client.post(self.url, self.charges, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(DischargeRecord.objects.count(), 1)

    def test_negative_charges_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            self.url, {**self.charges, "medicine_cost": "-50.00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_patient_cannot_discharge_themselves(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(self.url, self.charges, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_days_spent_is_server_derived(self):
        """A client-supplied day count must be ignored."""
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            self.url, {**self.charges, "days_spent": 999}, format="json"
        )
        self.assertEqual(response.data["days_spent"], 3)


class InvoiceAccessTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x", role=Role.DOCTOR
        )
        self.doctor = Doctor.objects.create(user=doctor_user, is_approved=True)

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )
        self.patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough",
            assigned_doctor=self.doctor, is_approved=True,
        )
        self.stranger = User.objects.create_user(
            username="ram", email="ram@x.com", password="x", role=Role.PATIENT
        )
        Patient.objects.create(user=self.stranger, symptoms="Fever", is_approved=True)

        self.record = DischargeRecord.objects.create(
            patient=self.patient, patient_name="Asha Rai",
            admit_date=date.today() - timedelta(days=2), release_date=date.today(),
            days_spent=2, room_charge_per_day=Decimal("1000.00"),
        )
        self.url = reverse("invoice-pdf", args=[self.record.id])

    def test_owner_downloads_pdf(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_admin_downloads_pdf(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_200_OK)

    def test_stranger_forbidden(self):
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_403_FORBIDDEN)

    def test_anonymous_rejected(self):
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_non_ascii_name_renders(self):
        """Upstream encoded as ISO-8859-1 and crashed on accented names."""
        self.record.patient_name = "Ashå Raí"
        self.record.save()
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(self.url).status_code, status.HTTP_200_OK)


class DischargeListScopingTests(APITestCase):
    def setUp(self):
        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )
        patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough", is_approved=True
        )
        self.stranger = User.objects.create_user(
            username="ram", email="ram@x.com", password="x", role=Role.PATIENT
        )
        Patient.objects.create(user=self.stranger, symptoms="Fever", is_approved=True)

        DischargeRecord.objects.create(
            patient=patient, patient_name="Asha Rai",
            admit_date=date.today(), release_date=date.today(), days_spent=1,
        )

    def test_patient_sees_only_their_invoices(self):
        self.client.force_authenticate(self.patient_user)
        self.assertEqual(self.client.get(reverse("discharge-list")).data["count"], 1)

    def test_stranger_sees_none(self):
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(reverse("discharge-list")).data["count"], 0)
