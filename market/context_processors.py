from .models import Item, Notification, Report


def notifications(request):
    """向所有模板注入站内信未读数与管理员待审数量。"""
    context = {"unread_notifications": 0, "pending_moderation_total": 0}
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return context

    context["unread_notifications"] = Notification.objects.filter(
        recipient=user, is_read=False
    ).count()

    if user.is_platform_admin:
        context["pending_moderation_total"] = Item.objects.filter(
            status=Item.Status.PENDING
        ).count() + Report.objects.filter(status=Report.Status.PENDING).count()

    return context