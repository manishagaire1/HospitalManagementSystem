"""Doctor endpoints.

Developed by: Manisha Gaire
"""

from datetime import date as date_cls

from accounts.permissions import IsAdmin
from django.db.models import Count
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import Availability, Department, Doctor
from .scheduling import free_slots
from .serializers import AvailabilitySerializer, DoctorPublicSerializer, DoctorSerializer


@extend_schema(tags=["doctors"])
class DoctorViewSet(viewsets.ModelViewSet):
    # The annotate() adds a GROUP BY, which discards Meta.ordering — so the
    # ordering is restated here to keep pagination deterministic.
    queryset = (
        Doctor.objects.select_related("user")
        .annotate(patient_count=Count("patients"))
        .order_by("-created_at", "id")
    )
    serializer_class = DoctorSerializer

    def get_permissions(self):
        # Any signed-in user may browse the roster and read a schedule; only
        # admins may change the roster. Availability writes are checked against
        # the doctor themselves, in the action.
        if self.action in (
            "list", "retrieve", "departments", "me",
            "availability", "slots", "remove_window",
        ):
            return super().get_permissions()
        return [IsAdmin()]

    def get_serializer_class(self):
        # Patients get the redacted view; staff get the full record.
        if self.request.user.is_authenticated and self.request.user.is_patient_role:
            return DoctorPublicSerializer
        return DoctorSerializer

    def get_queryset(self):
        qs = self.queryset
        user = self.request.user

        # Patients only ever see approved doctors.
        if user.is_authenticated and user.is_patient_role:
            qs = qs.filter(is_approved=True)

        if (approved := self.request.query_params.get("approved")) is not None:
            qs = qs.filter(is_approved=approved.lower() in {"1", "true", "yes"})
        if department := self.request.query_params.get("department"):
            qs = qs.filter(department=department)
        if search := self.request.query_params.get("search"):
            qs = qs.filter(user__first_name__icontains=search) | qs.filter(
                user__last_name__icontains=search
            )
        return qs

    @extend_schema(tags=["doctors"])
    @action(detail=False, methods=["get"])
    def departments(self, request):
        return Response(
            [{"value": value, "label": label} for value, label in Department.choices]
        )

    @extend_schema(tags=["doctors"], responses=DoctorSerializer)
    @action(detail=False, methods=["get"])
    def me(self, request):
        """The signed-in doctor's own profile.

        The client needs its own doctor id to manage a schedule, and deriving
        it by searching the roster would mean shipping the whole list first.
        """
        doctor = self.queryset.filter(user=request.user).first()
        if doctor is None:
            raise ValidationError({"detail": "You do not have a doctor profile."})
        return Response(DoctorSerializer(doctor).data)

    def _require_own_schedule(self, doctor):
        """A doctor owns their own diary; an admin may edit anyone's."""
        user = self.request.user
        if not (user.is_admin_role or doctor.user_id == user.id):
            raise PermissionDenied("You may only change your own availability.")

    @extend_schema(tags=["doctors"], responses=AvailabilitySerializer(many=True))
    @action(detail=True, methods=["get", "post"])
    def availability(self, request, pk=None):
        """Read a doctor's weekly windows, or publish another one."""
        doctor = self.get_object()

        if request.method == "GET":
            return Response(
                AvailabilitySerializer(doctor.availability.all(), many=True).data
            )

        self._require_own_schedule(doctor)
        serializer = AvailabilitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(doctor=doctor)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["doctors"])
    @action(
        detail=True,
        methods=["delete"],
        url_path=r"availability/(?P<window_id>[0-9]+)",
    )
    def remove_window(self, request, pk=None, window_id=None):
        doctor = self.get_object()
        self._require_own_schedule(doctor)
        deleted, _ = Availability.objects.filter(id=window_id, doctor=doctor).delete()
        if not deleted:
            raise ValidationError({"detail": "No such window for this doctor."})
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["doctors"],
        parameters=[
            OpenApiParameter("date", str, description="Day to list, as YYYY-MM-DD.")
        ],
    )
    @action(detail=True, methods=["get"])
    def slots(self, request, pk=None):
        """Free appointment slots on a given day, derived from availability."""
        doctor = self.get_object()
        raw = request.query_params.get("date")
        try:
            day = date_cls.fromisoformat(raw) if raw else date_cls.today()
        except ValueError:
            raise ValidationError({"date": "Expected a date as YYYY-MM-DD."}) from None

        return Response(
            {
                "date": day.isoformat(),
                "publishes_availability": doctor.availability.exists(),
                "slots": [s.isoformat() for s in free_slots(doctor, day)],
            }
        )

    @extend_schema(tags=["doctors"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def approve(self, request, pk=None):
        doctor = self.get_object()
        doctor.is_approved = True
        doctor.save(update_fields=["is_approved"])
        return Response(DoctorSerializer(doctor).data)

    @extend_schema(tags=["doctors"])
    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    def reject(self, request, pk=None):
        doctor = self.get_object()
        user = doctor.user
        doctor.delete()
        user.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
