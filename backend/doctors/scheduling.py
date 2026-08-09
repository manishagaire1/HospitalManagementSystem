"""Turning a doctor's weekly windows into concrete bookable slots.

Developed by: Manisha Gaire

Kept apart from both the views and the appointment serializer because both need
the same answer: the slots endpoint renders them, and booking validates against
them. One implementation means the two can never disagree.
"""

from datetime import datetime, timedelta

from django.utils import timezone


def _windows_for(doctor, day):
    return doctor.availability.filter(weekday=day.weekday())


def slot_times(doctor, day):
    """Every slot start a doctor's published windows produce on `day`.

    Returns aware datetimes in the active timezone, in chronological order,
    regardless of whether they are already taken.
    """
    slots = []
    for window in _windows_for(doctor, day):
        step = timedelta(minutes=window.slot_minutes or 30)
        cursor = timezone.make_aware(datetime.combine(day, window.start_time))
        end = timezone.make_aware(datetime.combine(day, window.end_time))
        # The last slot must *finish* inside the window, so a 30-minute slot
        # never runs past a window that ends at 17:00.
        while cursor + step <= end:
            slots.append(cursor)
            cursor += step
    return sorted(slots)


def taken_times(doctor, day):
    """Slot starts already held by a live booking on `day`."""
    from appointments.models import Appointment, AppointmentStatus

    start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
    return set(
        Appointment.objects.filter(
            doctor=doctor,
            scheduled_for__gte=start,
            scheduled_for__lt=start + timedelta(days=1),
            status__in=[AppointmentStatus.PENDING, AppointmentStatus.APPROVED],
        ).values_list("scheduled_for", flat=True)
    )


def free_slots(doctor, day):
    """Bookable slots: published, not already taken, and not in the past."""
    now = timezone.now()
    taken = taken_times(doctor, day)
    return [s for s in slot_times(doctor, day) if s > now and s not in taken]


def publishes_availability(doctor):
    """Whether this doctor has opted into slot-based booking at all.

    A doctor with no published windows keeps the old free-form behaviour, so
    adding this feature does not lock existing doctors out of being booked.
    """
    return doctor.availability.exists()


def is_bookable(doctor, when):
    """Does `when` land on one of this doctor's published slot starts?"""
    return when in set(slot_times(doctor, timezone.localtime(when).date()))
