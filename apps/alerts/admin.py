from django.contrib import admin
from unfold.admin import ModelAdmin

from .models import Alert


@admin.register(Alert)
class AlertAdmin(ModelAdmin):
    list_display = ("kind", "message", "site", "handled", "created_at")
    list_filter = ("kind", "handled", "site")
