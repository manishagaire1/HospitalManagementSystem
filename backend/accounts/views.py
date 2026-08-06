"""Authentication endpoints.

Developed by: Manisha Gaire
"""

from django.db.models import Count, Q
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from appointments.models import Appointment, AppointmentStatus
from doctors.models import Doctor
from patients.models import Patient

from .permissions import IsAdmin
from .serializers import (
    ChangePasswordSerializer,
    LoginSerializer,
    RegistrationSerializer,
    UserSerializer,
)


@extend_schema(tags=["auth"])
class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(
            {
                "user": UserSerializer(user).data,
                "detail": "Registration successful. An administrator must approve "
                "your account before you can sign in.",
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema(tags=["auth"])
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]


@extend_schema(tags=["auth"])
class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


@extend_schema(
    tags=["auth"],
    request=ChangePasswordSerializer,
    responses=OpenApiResponse(description="Password updated."),
)
class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password updated."})


@extend_schema(
    tags=["dashboard"],
    responses=inline_serializer(
        name="AdminDashboard",
        fields={
            "doctors": serializers.DictField(child=serializers.IntegerField()),
            "patients": serializers.DictField(child=serializers.IntegerField()),
            "appointments": serializers.DictField(child=serializers.IntegerField()),
        },
    ),
)
class AdminDashboardView(APIView):
    """Aggregate counts for the admin landing screen.

    Upstream ran roughly a dozen separate `.count()` queries to build this page.
    These are grouped into three aggregate queries instead.
    """

    permission_classes = [IsAdmin]

    def get(self, request):
        doctors = Doctor.objects.aggregate(
            total=Count("id"),
            approved=Count("id", filter=Q(is_approved=True)),
            pending=Count("id", filter=Q(is_approved=False)),
        )
        patients = Patient.objects.aggregate(
            total=Count("id"),
            approved=Count("id", filter=Q(is_approved=True)),
            pending=Count("id", filter=Q(is_approved=False)),
            admitted=Count("id", filter=Q(is_approved=True, is_discharged=False)),
        )
        appointments = Appointment.objects.aggregate(
            total=Count("id"),
            pending=Count("id", filter=Q(status=AppointmentStatus.PENDING)),
            approved=Count("id", filter=Q(status=AppointmentStatus.APPROVED)),
        )
        return Response(
            {"doctors": doctors, "patients": patients, "appointments": appointments}
        )
