"""Billing serializers.

Developed by: Manisha Gaire
"""

from decimal import Decimal

from rest_framework import serializers

from .models import DischargeRecord


class DischargeRecordSerializer(serializers.ModelSerializer):
    room_charge_total = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True
    )
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = DischargeRecord
        fields = (
            "id",
            "patient",
            "patient_name",
            "doctor_name",
            "address",
            "mobile",
            "symptoms",
            "admit_date",
            "release_date",
            "days_spent",
            "room_charge_per_day",
            "room_charge_total",
            "medicine_cost",
            "doctor_fee",
            "other_charge",
            "total",
            "created_at",
        )
        read_only_fields = fields


class DischargeRequestSerializer(serializers.Serializer):
    """The charges an admin supplies when discharging a patient.

    Everything else on the invoice — names, dates, days spent — is derived
    server-side from the patient record. The client cannot dictate them, which
    is what stops a caller from writing an invoice with an arbitrary day count.
    """

    room_charge_per_day = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00")
    )
    medicine_cost = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    doctor_fee = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
    other_charge = serializers.DecimalField(
        max_digits=10, decimal_places=2, min_value=Decimal("0.00"), default=Decimal("0.00")
    )
