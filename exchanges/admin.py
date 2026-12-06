from django.contrib import admin

from .models import ExchangeRequest


@admin.register(ExchangeRequest)
class ExchangeRequestAdmin(admin.ModelAdmin):
    list_display = ("sender", "receiver", "requested_skill", "offered_skill", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("sender__username", "receiver__username")
