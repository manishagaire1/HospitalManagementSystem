from django.contrib import admin

from .models import DischargeRecord


@admin.register(DischargeRecord)
class DischargeRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "patient_name", "release_date", "days_spent", "total")
    search_fields = ("patient_name",)
    date_hierarchy = "release_date"
