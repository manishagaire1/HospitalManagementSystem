"""Billing and discharge endpoints.

Developed by: Manisha Gaire
"""

import io
from datetime import date

from accounts.permissions import IsAdmin
from django.db import transaction
from django.http import HttpResponse
from django.template.loader import get_template
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from patients.models import Patient
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView
from xhtml2pdf import pisa

from .models import DischargeRecord
from .serializers import DischargeRecordSerializer, DischargeRequestSerializer


@extend_schema(tags=["billing"])
class DischargeRecordViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = DischargeRecord.objects.select_related("patient__user")
    serializer_class = DischargeRecordSerializer

    def get_queryset(self):
        qs = self.queryset
        user = self.request.user
        if user.is_admin_role:
            return qs
        if user.is_doctor_role:
            return qs.filter(patient__assigned_doctor__user=user)
        return qs.filter(patient__user=user)


@extend_schema(
    tags=["billing"],
    request=DischargeRequestSerializer,
    responses={201: DischargeRecordSerializer},
)
class DischargePatientView(APIView):
    """Discharge a patient and issue their invoice.

    The write is atomic: either the discharge record exists and the patient is
    marked discharged, or neither happened. Upstream saved the invoice and
    updated the patient separately, so a crash between the two produced an
    invoice for a patient still listed as admitted.
    """

    permission_classes = [IsAdmin]

    @transaction.atomic
    def post(self, request, pk):
        patient = (
            Patient.objects.select_for_update()
            .select_related("user", "assigned_doctor__user")
            .filter(pk=pk)
            .first()
        )
        if patient is None:
            return Response(
                {"detail": "Patient not found."}, status=status.HTTP_404_NOT_FOUND
            )
        if patient.is_discharged:
            return Response(
                {"detail": "This patient has already been discharged."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = DischargeRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        charges = serializer.validated_data

        release_date = date.today()
        record = DischargeRecord.objects.create(
            patient=patient,
            patient_name=patient.name,
            doctor_name=patient.assigned_doctor.name if patient.assigned_doctor else "",
            address=patient.address,
            mobile=patient.mobile,
            symptoms=patient.symptoms,
            admit_date=patient.admit_date,
            release_date=release_date,
            days_spent=max((release_date - patient.admit_date).days, 1),
            **charges,
        )

        patient.is_discharged = True
        patient.discharge_date = release_date
        patient.save(update_fields=["is_discharged", "discharge_date"])

        return Response(
            DischargeRecordSerializer(record).data, status=status.HTTP_201_CREATED
        )


@extend_schema(
    tags=["billing"],
    responses=OpenApiResponse(
        response=OpenApiTypes.BINARY, description="PDF invoice download."
    ),
)
class InvoicePDFView(APIView):
    """Render a discharge record as a downloadable PDF invoice."""

    def get(self, request, pk):
        record = (
            DischargeRecord.objects.select_related("patient__user")
            .filter(pk=pk)
            .first()
        )
        if record is None:
            return Response(
                {"detail": "Invoice not found."}, status=status.HTTP_404_NOT_FOUND
            )

        user = request.user
        is_owner = record.patient.user_id == user.id
        is_treating_doctor = (
            record.patient.assigned_doctor
            and record.patient.assigned_doctor.user_id == user.id
        )
        if not (user.is_admin_role or is_owner or is_treating_doctor):
            raise PermissionDenied("You may only download your own invoices.")

        html = get_template("billing/invoice.html").render({"record": record})
        buffer = io.BytesIO()
        # UTF-8 so non-ASCII patient names survive; upstream used ISO-8859-1
        # and raised UnicodeEncodeError on any accented character.
        result = pisa.pisaDocument(io.BytesIO(html.encode("utf-8")), buffer, encoding="utf-8")
        if result.err:
            return Response(
                {"detail": "Could not render the invoice PDF."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = (
            f'attachment; filename="invoice-{record.pk}.pdf"'
        )
        return response
