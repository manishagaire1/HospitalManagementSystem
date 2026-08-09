"""Role-based permission classes.

Developed by: Manisha Gaire

Upstream guarded views with `@user_passes_test(is_admin)`, which redirects an
unauthorised user to a login page. An API must answer with a status code
instead, so these are DRF permissions returning 403.
"""

from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    message = "Administrator access required."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin_role)


class IsApproved(BasePermission):
    """Blocks doctors and patients whose account an admin has not approved."""

    message = "Your account is awaiting administrator approval."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_approved)
