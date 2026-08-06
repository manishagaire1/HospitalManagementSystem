"""Discharge records and invoicing.

Developed by: Manisha Gaire

Upstream computed the invoice total by writing the same four-term sum out three
separate times in the discharge view, and stored charges as integers so no
invoice could carry cents. Here the arithmetic lives in one property and money
is Decimal throughout.
"""

from decimal import Decimal

from django.db import models

from patients.models import Patient


class DischargeRecord(models.Model):
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="discharge_records"
    )

    # Snapshot of who was treated and by whom. Denormalised on purpose: an
    # invoice is a historical document and must not change if the patient later
    # edits their address or the doctor leaves the hospital.
    patient_name = models.CharField(max_length=120)
    doctor_name = models.CharField(max_length=120, blank=True)
    address = models.CharField(max_length=200, blank=True)
    mobile = models.CharField(max_length=20, blank=True)
    symptoms = models.TextField(max_length=500, blank=True)

    admit_date = models.DateField()
    release_date = models.DateField()
    days_spent = models.PositiveIntegerField()

    room_charge_per_day = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    medicine_cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    doctor_fee = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    other_charge = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invoice #{self.pk} — {self.patient_name} ({self.total})"

    @property
    def room_charge_total(self):
        return self.room_charge_per_day * self.days_spent

    @property
    def total(self):
        return (
            self.room_charge_total
            + self.medicine_cost
            + self.doctor_fee
            + self.other_charge
        )
