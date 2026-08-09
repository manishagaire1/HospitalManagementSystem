"""Tests for medical records: who may write one, and who may read it.

Developed by: Manisha Gaire
"""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from appointments.models import Appointment, AppointmentStatus
from doctors.models import Doctor
from patients.models import Patient
from records.models import MedicalRecord, Prescription


class MedicalRecordTestCase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        self.doctor, self.doctor_user = self._doctor("dr1", "Sana")
        self.other_doctor, self.other_doctor_user = self._doctor("dr2", "Bimal")

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x",
            first_name="Asha", last_name="Rai", role=Role.PATIENT,
        )
        self.patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough",
            assigned_doctor=self.doctor, is_approved=True,
        )
        self.appointment = Appointment.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            scheduled_for=timezone.now() + timedelta(days=1),
            status=AppointmentStatus.APPROVED,
        )

    def _doctor(self, username, first_name):
        user = User.objects.create_user(
            username=username, email=f"{username}@x.com", password="x",
            first_name=first_name, last_name="Thapa", role=Role.DOCTOR,
        )
        return Doctor.objects.create(user=user, is_approved=True), user

    def _payload(self, **overrides):
        payload = {
            "appointment_id": self.appointment.id,
            "diagnosis": "Acute bronchitis",
            "notes": "Chest clear on follow-up breathing.",
            "prescriptions": [
                {"medicine": "Amoxicillin", "dosage": "500mg",
                 "frequency": "Twice daily", "duration_days": 5},
                {"medicine": "Paracetamol", "dosage": "500mg", "frequency": "As needed"},
            ],
        }
        payload.update(overrides)
        return payload


class WritingRecordsTests(MedicalRecordTestCase):
    def test_treating_doctor_writes_a_record_with_prescriptions(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(response.data["prescriptions"]), 2)
        self.assertEqual(response.data["patient_name"], "Asha Rai")

        record = MedicalRecord.objects.get()
        self.assertEqual(record.patient, self.patient)
        self.assertEqual(record.doctor, self.doctor)
        self.assertEqual(record.created_by, self.doctor_user)

    def test_writing_a_record_completes_the_appointment(self):
        """The write-up is what marks the visit finished."""
        self.client.force_authenticate(self.doctor_user)
        self.client.post(reverse("record-list"), self._payload(), format="json")
        self.appointment.refresh_from_db()
        self.assertEqual(self.appointment.status, AppointmentStatus.COMPLETED)

    def test_patient_cannot_write_their_own_diagnosis(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(MedicalRecord.objects.exists())

    def test_another_doctor_cannot_write_into_this_consultation(self):
        self.client.force_authenticate(self.other_doctor_user)
        response = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_pending_appointment_cannot_be_written_up(self):
        self.appointment.status = AppointmentStatus.PENDING
        self.appointment.save()
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelled_appointment_cannot_be_written_up(self):
        self.appointment.status = AppointmentStatus.CANCELLED
        self.appointment.save()
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_one_record_per_appointment(self):
        self.client.force_authenticate(self.doctor_user)
        self.client.post(reverse("record-list"), self._payload(), format="json")
        second = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        )
        self.assertEqual(second.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(MedicalRecord.objects.count(), 1)

    def test_editing_replaces_the_prescription_sheet(self):
        self.client.force_authenticate(self.doctor_user)
        created = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        ).data
        response = self.client.patch(
            reverse("record-detail", args=[created["id"]]),
            {"diagnosis": "Viral bronchitis",
             "prescriptions": [{"medicine": "Rest", "frequency": "3 days"}]},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["diagnosis"], "Viral bronchitis")
        self.assertEqual(
            list(Prescription.objects.values_list("medicine", flat=True)), ["Rest"]
        )

    def test_doctor_cannot_edit_another_doctors_record(self):
        self.client.force_authenticate(self.doctor_user)
        created = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        ).data
        self.client.force_authenticate(self.other_doctor_user)
        response = self.client.patch(
            reverse("record-detail", args=[created["id"]]),
            {"diagnosis": "Something else"}, format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_doctor_cannot_delete_a_record(self):
        """Clinical history is not the treating doctor's to erase."""
        self.client.force_authenticate(self.doctor_user)
        created = self.client.post(
            reverse("record-list"), self._payload(), format="json"
        ).data
        response = self.client.delete(reverse("record-detail", args=[created["id"]]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(MedicalRecord.objects.exists())


class ReadingRecordsTests(MedicalRecordTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_authenticate(self.doctor_user)
        self.client.post(reverse("record-list"), self._payload(), format="json")

        # A second patient, seen by the other doctor.
        other_patient_user = User.objects.create_user(
            username="ram", email="ram@x.com", password="x", role=Role.PATIENT
        )
        other_patient = Patient.objects.create(
            user=other_patient_user, symptoms="Fever", is_approved=True
        )
        other_appointment = Appointment.objects.create(
            patient=other_patient,
            doctor=self.other_doctor,
            scheduled_for=timezone.now() + timedelta(days=2),
            status=AppointmentStatus.APPROVED,
        )
        self.other_record = MedicalRecord.objects.create(
            appointment=other_appointment,
            patient=other_patient,
            doctor=self.other_doctor,
            diagnosis="Influenza",
        )
        self.client.force_authenticate(None)

    def test_patient_reads_only_their_own_history(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("record-list"))
        self.assertEqual(
            [r["diagnosis"] for r in response.data["results"]], ["Acute bronchitis"]
        )

    def test_doctor_reads_only_records_they_wrote(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.get(reverse("record-list"))
        self.assertEqual(
            [r["diagnosis"] for r in response.data["results"]], ["Acute bronchitis"]
        )

    def test_admin_reads_every_record(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get(reverse("record-list")).data["count"], 2)

    def test_another_patients_record_is_not_reachable_by_id(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(
            reverse("record-detail", args=[self.other_record.id])
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_records_require_authentication(self):
        self.assertEqual(
            self.client.get(reverse("record-list")).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
