"""Tests for the doctor roster: visibility, redaction, approval and schedules.

Developed by: Manisha Gaire
"""

from datetime import date, time, timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import Role, User
from appointments.models import Appointment, AppointmentStatus
from doctors.models import Availability, Department, Doctor
from patients.models import Patient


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


class AvailabilityTests(APITestCase):
    """Publishing and editing a doctor's weekly windows."""

    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", email="a@x.com", password="x", role=Role.ADMIN
        )
        self.doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x", role=Role.DOCTOR
        )
        self.doctor = Doctor.objects.create(user=self.doctor_user, is_approved=True)

        self.other_user = User.objects.create_user(
            username="dr2", email="dr2@x.com", password="x", role=Role.DOCTOR
        )
        self.other = Doctor.objects.create(user=self.other_user, is_approved=True)

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )
        self.url = reverse("doctor-availability", args=[self.doctor.id])
        self.window = {
            "weekday": Availability.Weekday.MONDAY,
            "start_time": "09:00",
            "end_time": "12:00",
            "slot_minutes": 30,
        }

    def test_doctor_publishes_a_window(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(self.url, self.window, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["weekday_display"], "Monday")
        self.assertEqual(self.doctor.availability.count(), 1)

    def test_another_doctor_cannot_edit_this_diary(self):
        self.client.force_authenticate(self.other_user)
        response = self.client.post(self.url, self.window, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(self.doctor.availability.exists())

    def test_patient_cannot_edit_a_doctors_diary(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(self.url, self.window, format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_admin_may_edit_any_diary(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(self.url, self.window, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_anyone_signed_in_may_read_a_schedule(self):
        Availability.objects.create(
            doctor=self.doctor, weekday=0, start_time=time(9), end_time=time(12)
        )
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(self.url)
        self.assertEqual(len(response.data), 1)

    def test_a_window_must_end_after_it_starts(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.post(
            self.url, {**self.window, "end_time": "08:00"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_doctor_removes_their_own_window(self):
        window = Availability.objects.create(
            doctor=self.doctor, weekday=0, start_time=time(9), end_time=time(12)
        )
        self.client.force_authenticate(self.doctor_user)
        response = self.client.delete(
            reverse("doctor-remove-window", args=[self.doctor.id, window.id])
        )
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Availability.objects.exists())

    def test_removing_another_doctors_window_is_refused(self):
        window = Availability.objects.create(
            doctor=self.doctor, weekday=0, start_time=time(9), end_time=time(12)
        )
        self.client.force_authenticate(self.other_user)
        response = self.client.delete(
            reverse("doctor-remove-window", args=[self.doctor.id, window.id])
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Availability.objects.exists())


class SlotTests(APITestCase):
    """Deriving bookable slots, and holding booking to them."""

    def setUp(self):
        self.doctor_user = User.objects.create_user(
            username="dr", email="dr@x.com", password="x", role=Role.DOCTOR
        )
        self.doctor = Doctor.objects.create(user=self.doctor_user, is_approved=True)

        self.patient_user = User.objects.create_user(
            username="asha", email="asha@x.com", password="x", role=Role.PATIENT
        )
        self.patient = Patient.objects.create(
            user=self.patient_user, symptoms="Cough", is_approved=True
        )

        # A Monday comfortably in the future, so "not in the past" never bites.
        today = date.today()
        self.monday = today + timedelta(days=(7 - today.weekday()) % 7 or 7)

    def _publish(self, start=time(9), end=time(12), minutes=30, weekday=0):
        return Availability.objects.create(
            doctor=self.doctor, weekday=weekday,
            start_time=start, end_time=end, slot_minutes=minutes,
        )

    def _slots(self, day=None):
        self.client.force_authenticate(self.patient_user)
        return self.client.get(
            reverse("doctor-slots", args=[self.doctor.id]),
            {"date": (day or self.monday).isoformat()},
        )

    def test_a_window_divides_into_slots(self):
        self._publish()  # 09:00–12:00 in 30-minute slots
        response = self._slots()
        self.assertTrue(response.data["publishes_availability"])
        self.assertEqual(len(response.data["slots"]), 6)

    def test_a_slot_never_runs_past_the_end_of_the_window(self):
        """45-minute slots in a two-hour window give two, not three."""
        self._publish(start=time(9), end=time(11), minutes=45)
        self.assertEqual(len(self._slots().data["slots"]), 2)

    def test_no_slots_on_a_day_with_no_window(self):
        self._publish(weekday=0)
        tuesday = self.monday + timedelta(days=1)
        self.assertEqual(self._slots(tuesday).data["slots"], [])

    def test_a_booked_slot_disappears_from_the_list(self):
        self._publish()
        first = self._slots().data["slots"][0]
        Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            scheduled_for=first, status=AppointmentStatus.APPROVED,
        )
        remaining = self._slots().data["slots"]
        self.assertEqual(len(remaining), 5)
        self.assertNotIn(first, remaining)

    def test_a_cancelled_booking_frees_its_slot(self):
        self._publish()
        first = self._slots().data["slots"][0]
        Appointment.objects.create(
            patient=self.patient, doctor=self.doctor,
            scheduled_for=first, status=AppointmentStatus.CANCELLED,
        )
        self.assertIn(first, self._slots().data["slots"])

    def test_a_bad_date_is_rejected(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(
            reverse("doctor-slots", args=[self.doctor.id]), {"date": "not-a-date"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_booking_must_land_on_a_published_slot(self):
        self._publish()
        self.client.force_authenticate(self.patient_user)
        off_slot = timezone.make_aware(
            timezone.datetime.combine(self.monday, time(9, 17))
        )
        response = self.client.post(
            reverse("appointment-list"),
            {"doctor_id": self.doctor.id, "scheduled_for": off_slot.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("open slots", str(response.data["scheduled_for"]))

    def test_booking_on_a_published_slot_succeeds(self):
        self._publish()
        first = self._slots().data["slots"][0]
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(
            reverse("appointment-list"),
            {"doctor_id": self.doctor.id, "scheduled_for": first},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_a_doctor_without_windows_stays_bookable_at_any_time(self):
        """Adding availability must not lock existing doctors out of booking."""
        self.client.force_authenticate(self.patient_user)
        response = self.client.post(
            reverse("appointment-list"),
            {
                "doctor_id": self.doctor.id,
                "scheduled_for": (timezone.now() + timedelta(days=3)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_doctor_reads_their_own_profile(self):
        self.client.force_authenticate(self.doctor_user)
        response = self.client.get(reverse("doctor-me"))
        self.assertEqual(response.data["id"], self.doctor.id)

    def test_a_patient_has_no_doctor_profile(self):
        self.client.force_authenticate(self.patient_user)
        response = self.client.get(reverse("doctor-me"))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
