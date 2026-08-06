"""Authentication and user serializers.

Developed by: Manisha Gaire
"""

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from doctors.models import Doctor
from patients.models import Patient

from .models import Role, User


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    is_approved = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "role",
            "is_approved",
            "created_at",
        )
        read_only_fields = ("id", "role", "created_at")


class RegistrationSerializer(serializers.ModelSerializer):
    """Creates a user plus the profile row matching their role, atomically.

    Upstream saved the user, then the profile, then the group membership as
    three unguarded steps — a failure partway left an orphaned user who could
    log in but had no profile. This wraps the whole thing in one transaction.
    """

    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)
    role = serializers.ChoiceField(choices=[Role.DOCTOR, Role.PATIENT])

    # Profile fields — which ones apply depends on the role.
    address = serializers.CharField(required=False, allow_blank=True, max_length=200)
    mobile = serializers.CharField(required=False, allow_blank=True, max_length=20)
    department = serializers.CharField(required=False, allow_blank=True)
    symptoms = serializers.CharField(required=False, allow_blank=True, max_length=500)

    class Meta:
        model = User
        fields = (
            "username",
            "email",
            "first_name",
            "last_name",
            "password",
            "password_confirm",
            "role",
            "address",
            "mobile",
            "department",
            "symptoms",
        )

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({"password_confirm": "Passwords do not match."})
        if attrs["role"] == Role.PATIENT and not attrs.get("symptoms"):
            raise serializers.ValidationError(
                {"symptoms": "Symptoms are required when registering as a patient."}
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        profile_data = {
            key: validated_data.pop(key, "")
            for key in ("address", "mobile", "department", "symptoms")
        }
        password = validated_data.pop("password")
        role = validated_data["role"]

        user = User(**validated_data)
        user.set_password(password)
        user.save()

        if role == Role.DOCTOR:
            Doctor.objects.create(
                user=user,
                address=profile_data["address"],
                mobile=profile_data["mobile"],
                department=profile_data["department"] or "CARDIOLOGY",
            )
        else:
            Patient.objects.create(
                user=user,
                address=profile_data["address"],
                mobile=profile_data["mobile"],
                symptoms=profile_data["symptoms"],
            )
        return user


class LoginSerializer(TokenObtainPairSerializer):
    """Adds role and approval state to the token payload and the response.

    The client needs to know which dashboard to render the moment it logs in.
    Putting the role in the JWT means it does not have to make a second call
    just to find out.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        token["is_approved"] = user.is_approved
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user
