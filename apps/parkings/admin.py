from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from .models import Place, Site, Zone


class ZoneInline(TabularInline):
    model = Zone
    extra = 0

@admin.register(Site)
class SiteAdmin(ModelAdmin):
    list_display = ("name", "quarter", "city", "is_active")
    inlines = [ZoneInline]

@admin.register(Zone)
class ZoneAdmin(ModelAdmin):
    list_display = ("name", "site", "is_active")
    list_filter = ("site", "is_active")

@admin.register(Place)
class PlaceAdmin(ModelAdmin):
    list_display = ("code", "zone", "kind", "status")
    list_filter = ("zone__site", "kind", "status")
    search_fields = ("code",)
