from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    AuditLog,
    ClaimApplication,
    Item,
    Notification,
    Report,
    TradeOrder,
    User,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "role", "campus", "phone", "is_active", "is_banned")
    list_filter = ("role", "campus", "is_active", "is_banned")
    search_fields = ("username", "phone", "campus")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("校园信息", {"fields": ("role", "campus", "phone", "is_banned", "ban_reason")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("校园信息", {"fields": ("role", "campus", "phone")}),
    )


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "kind",
        "category",
        "campus",
        "price",
        "status",
        "publisher",
        "reviewer",
        "created_at",
    )
    list_filter = ("kind", "category", "campus", "status")
    search_fields = ("title", "description", "location", "publisher__username")
    readonly_fields = ("created_at", "updated_at", "reviewed_at")


@admin.register(ClaimApplication)
class ClaimAdmin(admin.ModelAdmin):
    list_display = ("id", "item", "claimant", "status", "reviewer", "created_at", "reviewed_at")
    list_filter = ("status",)
    search_fields = ("item__title", "claimant__username", "message")
    readonly_fields = ("created_at", "reviewed_at")


@admin.register(TradeOrder)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "item", "buyer", "seller", "price", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("item__title", "buyer__username", "seller__username")
    readonly_fields = ("created_at", "updated_at", "paid_at", "shipped_at", "completed_at", "cancelled_at")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "target_type", "reason", "status", "reporter", "reported_user", "handler", "created_at")
    list_filter = ("status", "target_type", "reason")
    search_fields = ("description", "handle_note", "reporter__username")
    readonly_fields = ("created_at", "handled_at")


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ("id", "recipient", "kind", "title", "is_read", "created_at")
    list_filter = ("kind", "is_read")
    search_fields = ("title", "content", "recipient__username")
    readonly_fields = ("created_at", "read_at")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("id", "actor", "action", "target_type", "target_id", "created_at")
    list_filter = ("action", "target_type")
    search_fields = ("detail", "actor__username")
    readonly_fields = ("created_at",)
