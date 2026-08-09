from django.contrib import admin

from .models import MedicalRecord, Prescription


class PrescriptionInline(admin.TabularInline):
    model = Prescription
    extra = 0


@admin.register(MedicalRecord)
class MedicalRecordAdmin(admin.ModelAdmin):
    list_display = ("patient", "doctor", "diagnosis", "follow_up_on", "created_at")
    list_filter = ("doctor__department",)
    search_fields = ("diagnosis", "patient__user__first_name", "patient__user__last_name")
    date_hierarchy = "created_at"
    inlines = [PrescriptionInline]
