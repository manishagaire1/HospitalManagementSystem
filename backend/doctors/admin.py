from django.contrib import admin

from .models import Doctor


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("name", "department", "consultation_fee", "is_approved")
    list_filter = ("department", "is_approved")
    search_fields = ("user__first_name", "user__last_name", "user__email")
    actions = ["approve_selected"]

    @admin.action(description="Approve selected doctors")
    def approve_selected(self, request, queryset):
        queryset.update(is_approved=True)
