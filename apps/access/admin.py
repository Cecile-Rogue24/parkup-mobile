from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Incident, Passage


@admin.register(Passage)
class PassageAdmin(ModelAdmin):
    list_display = ("plate", "gate", "result", "agent", "created_at")
    list_filter = ("result", "gate")

@admin.register(Incident)
class IncidentAdmin(ModelAdmin):
    list_display = ("ref", "kind", "location", "status", "urgent", "created_at")
    list_filter = ("status", "kind", "urgent")
