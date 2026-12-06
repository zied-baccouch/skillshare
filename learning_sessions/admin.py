from django.contrib import admin

from .models import LearningSession, Review


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0


@admin.register(LearningSession)
class LearningSessionAdmin(admin.ModelAdmin):
    list_display = ("topic", "exchange", "scheduled_at", "duration_minutes", "mode", "status")
    list_filter = ("status", "mode")
    search_fields = ("topic", "exchange__sender__username", "exchange__receiver__username")
    inlines = [ReviewInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("reviewer", "reviewee", "rating", "session", "created_at")
    list_filter = ("rating",)
