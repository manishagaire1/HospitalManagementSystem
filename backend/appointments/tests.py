"""Tests for appointment booking rules and data scoping.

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


class AppointmentTestBase(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="admin@x.com", password="x", role=Role.ADMIN
        )

        self.doctor_user = User.objects.create_user(
            username="drsana", email="sana@x.com", password="x",
            first_name="Sana", last_name="Thapa", role=Role.DOCTOR,
        )
        self.doctor = Doctor.objects.create(user=self.doctor_user, is_approved=True)

        self.other_doctor_user = User.objects.create_user(
            username="drbimal", email="bimal@x.com", password="x",
            first_name="Bimal", last_name="K", role=Role.DOCTOR,
        )
        self.other_doctor = Doctor.objects.create(user=self.other_doctor_user, is_approved=True)

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x",
            first_name="Asha", last_name="Rai", role=Role.PATIENT,
        )
        self.patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough",
            assigned_doctor=self.doctor, is_approved=True,
        )

        self.other_patient_user = User.objects.create_user(
            username="ram", email="ram@x.com", password="x", role=Role.PATIENT
        )
        self.other_patient = Patient.objects.create(
            user=self.other_patient_user, symptoms="Fever",
            assigned_doctor=self.other_doctor, is_approved=True,
        )

        self.future = timezone.now() + timedelta(days=7)

    def book(self, **overrides):
        payload = {
            "doctor_id": self.doctor.id,
            "scheduled_for": self.future.isoformat(),
            "description": "Chest tightness",
        }
        payload.update(overrides)
        return self.client.post(reverse("appointment-list"), payload, format="json")


class BookingRuleTests(AppointmentTestBase):
    def test_patient_can_book(self):
        self.client.force_authenticate(self.patient_user)
        response = self.book()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], AppointmentStatus.PENDING)

    def test_booking_is_bound_to_the_caller_not_the_payload(self):
        """A patient must not be able to book in someone else's name."""
        self.client.force_authenticate(self.patient_user)
        self.book(patient_id=self.other_patient.id)
        appointment = Appointment.objects.get()
        self.assertEqual(appointment.patient, self.patient)

    def test_past_dates_rejected(self):
        self.client.force_authenticate(self.patient_user)
        response = self.book(scheduled_for=(timezone.now() - timedelta(days=1)).isoformat())
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("scheduled_for", response.data)

    def test_double_booking_a_slot_rejected(self):
        self.client.force_authenticate(self.patient_user)
        self.book()
        response = self.book()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelled_slot_can_be_rebooked(self):
        """A freed slot must become available again."""
        self.client.force_authenticate(self.patient_user)
        first = self.book()
        Appointment.objects.filter(pk=first.data["id"]).update(
            status=AppointmentStatus.CANCELLED
        )
        self.assertEqual(self.book().status_code, status.HTTP_201_CREATED)

    def test_unapproved_patient_cannot_book(self):
        self.patient.is_approved = False
        self.patient.save()
        self.client.force_authenticate(self.patient_user)
        self.assertEqual(self.book().status_code, status.HTTP_403_FORBIDDEN)

    def test_doctor_cannot_create_appointments(self):
        self.client.force_authenticate(self.doctor_user)
        self.assertEqual(self.book().status_code, status.HTTP_403_FORBIDDEN)

    def test_unapproved_doctor_not_bookable(self):
        self.doctor.is_approved = False
        self.doctor.save()
        self.client.force_authenticate(self.patient_user)
        self.assertEqual(self.book().status_code, status.HTTP_400_BAD_REQUEST)


class AppointmentScopingTests(AppointmentTestBase):
    def setUp(self):
        super().setUp()
        self.mine = Appointment.objects.create(
            patient=self.patient, doctor=self.doctor, scheduled_for=self.future
        )
        self.theirs = Appointment.objects.create(
            patient=self.other_patient, doctor=self.other_doctor,
            scheduled_for=self.future + timedelta(hours=1),
        )

    def test_patient_sees_only_their_own(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("appointment-list"))
        ids = [row["id"] for row in response.data["results"]]
        self.assertEqual(ids, [self.mine.id])

    def test_doctor_sees_only_their_own(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.get(reverse("appointment-list"))
        ids = [row["id"] for row in response.data["results"]]
        self.assertEqual(ids, [self.mine.id])

    def test_admin_sees_all(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(reverse("appointment-list"))
        self.assertEqual(response.data["count"], 2)

    def test_patient_cannot_fetch_another_patients_appointment(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("appointment-detail", args=[self.theirs.id]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class AppointmentTransitionTests(AppointmentTestBase):
    def setUp(self):
        super().setUp()
        self.appointment = Appointment.objects.create(
            patient=self.patient, doctor=self.doctor, scheduled_for=self.future
        )

    def test_admin_approves(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(reverse("appointment-approve", args=[self.appointment.id]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], AppointmentStatus.APPROVED)

    def test_patient_cannot_approve_their_own_booking(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(reverse("appointment-approve", args=[self.appointment.id]))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_patient_can_cancel_their_own(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(reverse("appointment-cancel", args=[self.appointment.id]))
        self.assertEqual(response.data["status"], AppointmentStatus.CANCELLED)

    def test_completed_appointment_cannot_be_cancelled(self):
        self.appointment.status = AppointmentStatus.COMPLETED
        self.appointment.save()
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(reverse("appointment-cancel", args=[self.appointment.id]))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_only_treating_doctor_may_complete(self):
        self.client.force_authenticate(self.other_doctor_user)
        response = self.client.post(reverse("appointment-complete", args=[self.appointment.id]))
        # Not visible to that doctor at all, so it 404s before reaching the check.
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_treating_doctor_may_complete(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(reverse("appointment-complete", args=[self.appointment.id]))
        self.assertEqual(response.data["status"], AppointmentStatus.COMPLETED)
