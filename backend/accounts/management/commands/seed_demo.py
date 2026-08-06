"""Populate the database with a realistic demo dataset.

Developed by: Manisha Gaire

Usage:
    python manage.py seed_demo
    python manage.py seed_demo --reset   # wipe seeded data first
"""

import random
from datetime import date, timedelta
from decimal import Decimal

from accounts.models import Role, User
from appointments.models import Appointment, AppointmentStatus
from billing.models import DischargeRecord
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from doctors.models import Department, Doctor
from patients.models import Patient

PASSWORD = "Demo!Pass2026"

DOCTORS = [
    ("sana", "Sana", "Thapa", Department.CARDIOLOGY, "2500.00"),
    ("bimal", "Bimal", "Karki", Department.NEUROLOGY, "3000.00"),
    ("rita", "Rita", "Shrestha", Department.PEDIATRICS, "1800.00"),
    ("anil", "Anil", "Gurung", Department.EMERGENCY, "2200.00"),
    ("pooja", "Pooja", "Adhikari", Department.DERMATOLOGY, "2000.00"),
]

PATIENTS = [
    ("asha", "Asha", "Rai", "Persistent cough and mild fever"),
    ("ram", "Ram", "Bahadur", "Chest pain during exertion"),
    ("sita", "Sita", "Magar", "Recurring migraine headaches"),
    ("hari", "Hari", "Lama", "Skin rash on both forearms"),
    ("gita", "Gita", "Tamang", "Child with high fever and cold"),
    ("nabin", "Nabin", "Chhetri", "Fractured left wrist after a fall"),
]


class Command(BaseCommand):
    help = "Seed the database with demo doctors, patients, appointments and invoices."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing seeded users before creating new ones.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(2026)  # stable output across runs

        if options["reset"]:
            usernames = [u for u, *_ in DOCTORS] + [u for u, *_ in PATIENTS] + ["manisha"]
            deleted, _ = User.objects.filter(username__in=usernames).delete()
            self.stdout.write(self.style.WARNING(f"Removed {deleted} seeded objects."))

        admin = self._admin()
        doctors = [self._doctor(*row) for row in DOCTORS]
        patients = [
            self._patient(*row, doctors, index) for index, row in enumerate(PATIENTS)
        ]
        self._appointments(patients, doctors)

        # Invoice the first approved patient — the trailing entries are left
        # unapproved on purpose, and an unapproved patient cannot be discharged.
        self._invoice(next(p for p in patients if p.is_approved))

        self.stdout.write(self.style.SUCCESS("\nDemo data ready.\n"))
        self.stdout.write(f"  Admin    {admin.username} / AdminDemo!2026")
        self.stdout.write(f"  Doctor   {DOCTORS[0][0]} / {PASSWORD}")
        self.stdout.write(f"  Patient  {PATIENTS[0][0]} / {PASSWORD}")
        self.stdout.write(
            "\n  Two patients and one doctor are left unapproved so the "
            "approval queue has something in it.\n"
        )

    def _admin(self):
        admin, created = User.objects.get_or_create(
            username="manisha",
            defaults={
                "email": "manisha@medicare.local",
                "first_name": "Manisha",
                "last_name": "Gaire",
                "role": Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password("AdminDemo!2026")
            admin.save()
        return admin

    def _doctor(self, username, first, last, department, fee):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@medicare.local",
                "first_name": first,
                "last_name": last,
                "role": Role.DOCTOR,
            },
        )
        if created:
            user.set_password(PASSWORD)
            user.save()

        doctor, _ = Doctor.objects.get_or_create(
            user=user,
            defaults={
                "department": department,
                "consultation_fee": Decimal(fee),
                "mobile": f"98{random.randint(10000000, 99999999)}",
                "address": "Kathmandu, Nepal",
                # The last doctor stays pending so the queue is not empty.
                "is_approved": username != DOCTORS[-1][0],
            },
        )
        return doctor

    def _patient(self, username, first, last, symptoms, doctors, index):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                "email": f"{username}@example.com",
                "first_name": first,
                "last_name": last,
                "role": Role.PATIENT,
            },
        )
        if created:
            user.set_password(PASSWORD)
            user.save()

        approved = username not in {PATIENTS[-1][0], PATIENTS[-2][0]}
        patient, created_profile = Patient.objects.get_or_create(
            user=user,
            defaults={
                "symptoms": symptoms,
                "mobile": f"98{random.randint(10000000, 99999999)}",
                "address": "Kathmandu, Nepal",
                # Round-robin rather than random, so every approved doctor ends
                # up with at least one patient to demonstrate their dashboard.
                "assigned_doctor": doctors[index % 4] if approved else None,
                "is_approved": approved,
            },
        )
        if created_profile:
            # admit_date is auto_now_add, so backdate it with an update().
            Patient.objects.filter(pk=patient.pk).update(
                admit_date=date.today() - timedelta(days=random.randint(1, 12))
            )
            patient.refresh_from_db()
        return patient

    def _appointments(self, patients, doctors):
        if Appointment.objects.exists():
            return

        now = timezone.now()
        plans = [
            (0, 3, AppointmentStatus.APPROVED),
            (1, 5, AppointmentStatus.PENDING),
            (2, 8, AppointmentStatus.APPROVED),
            (0, 12, AppointmentStatus.PENDING),
            (3, -4, AppointmentStatus.COMPLETED),
            (1, -9, AppointmentStatus.COMPLETED),
        ]
        for patient_index, day_offset, appointment_status in plans:
            patient = patients[patient_index]
            if not patient.is_approved:
                continue
            Appointment.objects.create(
                patient=patient,
                doctor=patient.assigned_doctor or random.choice(doctors[:4]),
                scheduled_for=now + timedelta(days=day_offset, hours=random.randint(0, 6)),
                description=f"Follow-up regarding {patient.symptoms.lower()}",
                status=appointment_status,
            )

    def _invoice(self, patient):
        """Discharge one patient so the invoice screen has a row."""
        if DischargeRecord.objects.exists() or not patient.is_approved:
            return

        release = date.today()
        DischargeRecord.objects.create(
            patient=patient,
            patient_name=patient.name,
            doctor_name=patient.assigned_doctor.name if patient.assigned_doctor else "",
            address=patient.address,
            mobile=patient.mobile,
            symptoms=patient.symptoms,
            admit_date=patient.admit_date,
            release_date=release,
            days_spent=max((release - patient.admit_date).days, 1),
            room_charge_per_day=Decimal("1500.00"),
            medicine_cost=Decimal("3200.50"),
            doctor_fee=Decimal("2000.00"),
            other_charge=Decimal("450.00"),
        )
        patient.is_discharged = True
        patient.discharge_date = release
        patient.save(update_fields=["is_discharged", "discharge_date"])
