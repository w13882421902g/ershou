from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from .models import (
    AuditLog,
    ClaimApplication,
    Item,
    Notification,
    Report,
    TradeOrder,
    User,
)


def log_action(actor, action, target=None, detail="", target_type=None, target_id=None):
    if target is not None:
        target_type = target._meta.model_name
        target_id = target.pk
    return AuditLog.objects.create(
        actor=actor if getattr(actor, "pk", None) else None,
        action=action,
        target_type=target_type or "",
        target_id=target_id,
        detail=detail,
    )


def notify(recipient, kind, title, content="", link=""):
    """给用户投递一条站内信；接收人不存在时静默跳过。"""
    if recipient is None or not getattr(recipient, "pk", None):
        return None
    return Notification.objects.create(
        recipient=recipient,
        kind=kind,
        title=title,
        content=content,
        link=link,
    )


@transaction.atomic
def approve_item(item, reviewer, note=""):
    if item.status != Item.Status.PENDING:
        raise ValueError("只有待审核的信息可以通过。")

    item.status = Item.Status.ACTIVE
    item.reviewer = reviewer
    item.review_note = note
    item.reviewed_at = timezone.now()
    item.save(
        update_fields=[
            "status",
            "reviewer",
            "review_note",
            "reviewed_at",
            "updated_at",
        ]
    )

    notify(
        item.publisher,
        Notification.Kind.ITEM,
        "发布审核通过",
        f"你发布的《{item.title}》已通过审核，现已公开展示。",
        reverse("item_detail", args=[item.pk]),
    )
    log_action(reviewer, "approve_item", item, note or "审核通过")
    return item


@transaction.atomic
def reject_item(item, reviewer, note=""):
    if item.status != Item.Status.PENDING:
        raise ValueError("只有待审核的信息可以驳回。")

    item.status = Item.Status.REJECTED
    item.reviewer = reviewer
    item.review_note = note or "内容不符合平台发布规范。"
    item.reviewed_at = timezone.now()
    item.save(
        update_fields=[
            "status",
            "reviewer",
            "review_note",
            "reviewed_at",
            "updated_at",
        ]
    )

    notify(
        item.publisher,
        Notification.Kind.ITEM,
        "发布审核未通过",
        f"你发布的《{item.title}》未通过审核。原因：{item.review_note}。修改后可重新提交审核。",
        reverse("item_detail", args=[item.pk]),
    )
    log_action(reviewer, "reject_item", item, item.review_note)
    return item


@transaction.atomic
def approve_claim(claim, reviewer, note=""):
    if claim.status != ClaimApplication.Status.PENDING:
        raise ValueError("只有待审核的认领申请可以通过。")

    now = timezone.now()
    claim.status = ClaimApplication.Status.APPROVED
    claim.reviewer = reviewer
    claim.review_note = note
    claim.reviewed_at = now
    claim.save(update_fields=["status", "reviewer", "review_note", "reviewed_at"])

    item = claim.item
    item.status = Item.Status.CLAIMED
    item.save(update_fields=["status", "updated_at"])

    others = ClaimApplication.objects.filter(
        item=item, status=ClaimApplication.Status.PENDING
    ).exclude(pk=claim.pk)
    other_claimants = list(others.values_list("claimant_id", flat=True))
    others.update(
        status=ClaimApplication.Status.REJECTED,
        reviewer=reviewer,
        review_note="该物品已被其他同学认领。",
        reviewed_at=now,
    )

    notify(
        claim.claimant,
        Notification.Kind.CLAIM,
        "认领申请已通过",
        f"你对《{item.title}》的认领申请已通过，请尽快与发布人联系完成交接。"
        + (f"\n审核备注：{note}" if note else ""),
        reverse("item_detail", args=[item.pk]),
    )
    for claimant_id in other_claimants:
        notify(
            User.objects.filter(pk=claimant_id).first(),
            Notification.Kind.CLAIM,
            "认领申请未通过",
            f"《{item.title}》已被其他同学认领，你的申请已自动关闭。",
            reverse("item_detail", args=[item.pk]),
        )

    log_action(
        reviewer,
        "approve_claim",
        claim,
        f"通过认领申请：{claim.claimant.username}；备注：{note}",
    )
    return claim


@transaction.atomic
def reject_claim(claim, reviewer, note=""):
    if claim.status != ClaimApplication.Status.PENDING:
        raise ValueError("只有待审核的认领申请可以驳回。")

    claim.status = ClaimApplication.Status.REJECTED
    claim.reviewer = reviewer
    claim.review_note = note or "信息不完整或不符合认领条件。"
    claim.reviewed_at = timezone.now()
    claim.save(update_fields=["status", "reviewer", "review_note", "reviewed_at"])

    notify(
        claim.claimant,
        Notification.Kind.CLAIM,
        "认领申请被驳回",
        f"你对《{claim.item.title}》的认领申请被驳回。原因：{claim.review_note}",
        reverse("item_detail", args=[claim.item_id]),
    )
    log_action(reviewer, "reject_claim", claim, claim.review_note)
    return claim


@transaction.atomic
def cancel_claim(claim, user):
    if claim.claimant_id != user.pk:
        raise ValueError("只能撤销自己的认领申请。")
    if claim.status != ClaimApplication.Status.PENDING:
        raise ValueError("只有待审核的申请可以撤销。")

    claim.status = ClaimApplication.Status.CANCELLED
    claim.reviewed_at = timezone.now()
    claim.save(update_fields=["status", "reviewed_at"])
    log_action(user, "cancel_claim", claim, "申请人撤销认领申请")
    return claim


@transaction.atomic
def create_order(item, buyer, contact, address="", remark=""):
    if not item.can_order:
        raise ValueError("该商品当前不能下单。")
    if buyer.pk == item.publisher_id:
        raise ValueError("不能购买自己发布的商品。")

    active_statuses = [
        TradeOrder.Status.PENDING,
        TradeOrder.Status.PAID,
        TradeOrder.Status.SHIPPED,
    ]
    if TradeOrder.objects.filter(item=item, status__in=active_statuses).exists():
        raise ValueError("该商品已有进行中的订单。")

    order = TradeOrder.objects.create(
        item=item,
        buyer=buyer,
        seller=item.publisher,
        price=item.price,
        contact=contact,
        address=address,
        remark=remark,
    )
    item.status = Item.Status.RESERVED
    item.save(update_fields=["status", "updated_at"])

    notify(
        item.publisher,
        Notification.Kind.ORDER,
        "收到新的商品订单",
        f"{buyer.username} 下单了《{item.title}》，金额 ¥{order.price}。请及时付款/发货。",
        reverse("order_detail", args=[order.pk]),
    )
    log_action(buyer, "create_order", order, f"下单商品：{item.title}")
    return order


@transaction.atomic
def transition_order(order, action, user, note=""):
    allowed = {
        "pay": {TradeOrder.Status.PENDING: TradeOrder.Status.PAID},
        "ship": {TradeOrder.Status.PAID: TradeOrder.Status.SHIPPED},
        "complete": {TradeOrder.Status.SHIPPED: TradeOrder.Status.COMPLETED},
        "cancel": {
            TradeOrder.Status.PENDING: TradeOrder.Status.CANCELLED,
            TradeOrder.Status.PAID: TradeOrder.Status.CANCELLED,
        },
    }
    if action not in allowed:
        raise ValueError("不支持的订单操作。")

    current = order.status
    if current not in allowed[action]:
        raise ValueError(f"当前订单状态为“{order.get_status_display()}”，不能执行该操作。")

    now = timezone.now()
    order.status = allowed[action][current]
    update_fields = ["status", "updated_at"]

    if action == "pay":
        order.paid_at = now
        update_fields.append("paid_at")
    elif action == "ship":
        order.shipped_at = now
        update_fields.append("shipped_at")
    elif action == "complete":
        order.completed_at = now
        update_fields.append("completed_at")
        order.item.status = Item.Status.SOLD
        order.item.save(update_fields=["status", "updated_at"])
    elif action == "cancel":
        order.cancelled_at = now
        order.cancel_reason = note or "用户取消订单"
        update_fields.extend(["cancelled_at", "cancel_reason"])
        if not TradeOrder.objects.filter(
            item=order.item,
            status__in=[
                TradeOrder.Status.PENDING,
                TradeOrder.Status.PAID,
                TradeOrder.Status.SHIPPED,
            ],
        ).exclude(pk=order.pk).exists():
            order.item.status = Item.Status.ACTIVE
            order.item.save(update_fields=["status", "updated_at"])

    order.save(update_fields=update_fields)

    action_text = {
        "pay": "买家已付款",
        "ship": "卖家已发货",
        "complete": "交易已完成",
        "cancel": "订单已取消",
    }[action]
    link = reverse("order_detail", args=[order.pk])
    recipients = []
    if user.pk == order.buyer_id:
        recipients = [order.seller]
    elif user.pk == order.seller_id:
        recipients = [order.buyer]
    else:
        recipients = [order.buyer, order.seller]
    for recipient in recipients:
        notify(
            recipient,
            Notification.Kind.ORDER,
            f"订单#{order.pk}：{action_text}",
            f"《{order.item.title}》当前状态为“{order.get_status_display()}”。"
            + (f"\n备注：{note}" if note else ""),
            link,
        )

    log_action(user, f"order_{action}", order, note or order.get_status_display())
    return order


@transaction.atomic
def handle_report(report, handler, action, note=""):
    if report.status != Report.Status.PENDING:
        raise ValueError("该举报已经处理。")

    now = timezone.now()
    report.handler = handler
    report.handle_note = note
    report.handled_at = now

    if action == "reject":
        report.status = Report.Status.REJECTED
        report.save(update_fields=["status", "handler", "handle_note", "handled_at"])
        notify(
            report.reporter,
            Notification.Kind.REPORT,
            "举报处理结果：未认定违规",
            f"你提交的举报经核实暂未认定违规。"
            + (f"\n处理说明：{note}" if note else ""),
            reverse("item_detail", args=[report.item_id]) if report.item_id else "",
        )
        log_action(handler, "reject_report", report, note)
        return report

    if action not in {"remove", "ban", "remove_ban"}:
        raise ValueError("不支持的举报处理动作。")

    report.status = Report.Status.RESOLVED
    report.save(update_fields=["status", "handler", "handle_note", "handled_at"])

    if action in {"remove", "remove_ban"} and report.item_id:
        report.item.status = Item.Status.REMOVED
        report.item.save(update_fields=["status", "updated_at"])
        log_action(handler, "remove_item", report.item, note)

    if action in {"ban", "remove_ban"}:
        reported_user = report.reported_user
        if reported_user is None and report.item_id:
            reported_user = report.item.publisher
        if reported_user is not None:
            reported_user.is_banned = True
            reported_user.is_active = False
            reported_user.ban_reason = note or "违规行为经审核成立"
            reported_user.save(
                update_fields=["is_banned", "is_active", "ban_reason"]
            )
            notify(
                reported_user,
                Notification.Kind.SYSTEM,
                "账号已被封禁",
                f"原因：{reported_user.ban_reason}。如有异议可联系平台管理员申诉。",
            )
            log_action(handler, "ban_user", reported_user, note)

    notify(
        report.reporter,
        Notification.Kind.REPORT,
        "举报处理结果：已处理",
        f"你举报的内容已处理。"
        + (f"\n处理说明：{note}" if note else ""),
        reverse("item_detail", args=[report.item_id]) if report.item_id else "",
    )
    log_action(handler, "resolve_report", report, action)
    return report