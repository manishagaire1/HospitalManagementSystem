"""Role-based permission classes.

Developed by: Manisha Gaire

Upstream guarded views with `@user_passes_test(is_admin)`, which redirects an
unauthorised user to a login page. An API must answer with a status code
instead, so these are DRF permissions returning 403.
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAdmin(BasePermission):
    message = "Administrator access required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin_role)


class IsDoctor(BasePermission):
    message = "Doctor access required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_doctor_role)


class IsPatient(BasePermission):
    message = "Patient access required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_patient_role)


class IsApproved(BasePermission):
    """Blocks doctors and patients whose account an admin has not approved."""

    message = "Your account is awaiting administrator approval."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_approved)


class IsAdminOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return bool(request.user and request.user.is_authenticated)
        return bool(request.user and request.user.is_authenticated and request.user.is_admin_role)


class IsOwnerOrAdmin(BasePermission):
    """Object-level: the subject of a record, or an admin, may touch it.

    `owner_user_field` on the view names the dotted path from the object to its
    owning user, e.g. "patient.user". Defaults to "user".
    """

    message = "You may only access your own records."

    def has_object_permission(self, request, view, obj):
        if request.user.is_admin_role:
            return True
        path = getattr(view, "owner_user_field", "user")
        target = obj
        for part in path.split("."):
            target = getattr(target, part, None)
            if target is None:
                return False
        return target == request.user
