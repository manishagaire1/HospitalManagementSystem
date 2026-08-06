from django.contrib import admin

from .models import Patient


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("name", "assigned_doctor", "admit_date", "is_approved", "is_discharged")
    list_filter = ("is_approved", "is_discharged")
    search_fields = ("user__first_name", "user__last_name", "symptoms")
