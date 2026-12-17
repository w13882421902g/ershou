from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    ClaimForm,
    ItemForm,
    ModerationForm,
    OrderForm,
    ReportForm,
    UserRegisterForm,
)
from .models import (
    AuditLog,
    ClaimApplication,
    Item,
    Notification,
    Report,
    TradeOrder,
    User,
)
from .services import (
    log_action,
    approve_claim,
    approve_item,
    cancel_claim,
    create_order,
    handle_report,
    notify,
    reject_claim,
    reject_item,
    transition_order,
)


def _day_start(day):
    """返回本地时区当天 0 点，避开 MySQL 时区表缺失导致的 __date 查询失效。"""
    return timezone.make_aware(
        datetime.combine(day, time.min), timezone.get_current_timezone()
    )


def home(request):
    public_statuses = [Item.Status.ACTIVE, Item.Status.RESERVED]
    latest_items = (
        Item.objects.filter(status__in=public_statuses)
        .select_related("publisher")
        .order_by("-created_at")[:6]
    )
    claimed_items = (
        Item.objects.filter(kind__in=[Item.Kind.LOST, Item.Kind.FOUND], status=Item.Status.CLAIMED)
        .select_related("publisher")
        .order_by("-updated_at")[:4]
    )
    today = timezone.localdate()
    stats = {
        "active_items": Item.objects.filter(status__in=public_statuses).count(),
        "claimed_items": Item.objects.filter(
            kind__in=[Item.Kind.LOST, Item.Kind.FOUND],
            status=Item.Status.CLAIMED,
        ).count(),
        "completed_orders": TradeOrder.objects.filter(
            status=TradeOrder.Status.COMPLETED
        ).count(),
        "users": User.objects.count(),
        "today_items": Item.objects.filter(created_at__gte=_day_start(today)).count(),
    }
    is_admin = request.user.is_authenticated and request.user.is_platform_admin
    if is_admin:
        stats["pending_items"] = Item.objects.filter(
            status=Item.Status.PENDING
        ).count()
        stats["pending_reports"] = Report.objects.filter(
            status=Report.Status.PENDING
        ).count()

    return render(
        request,
        "market/home.html",
        {
            "latest_items": latest_items,
            "claimed_items": claimed_items,
            "stats": stats,
            "is_admin": is_admin,
        },
    )


def item_list(request):
    is_admin = request.user.is_authenticated and request.user.is_platform_admin
    items = Item.objects.select_related("publisher")
    if not is_admin:
        items = items.exclude(
            status__in=[Item.Status.PENDING, Item.Status.REJECTED, Item.Status.REMOVED]
        )

    kind = request.GET.get("kind", "")
    category = request.GET.get("category", "")
    campus = request.GET.get("campus", "")
    status = request.GET.get("status", "")
    keyword = request.GET.get("q", "").strip()
    min_price = request.GET.get("min_price", "").strip()
    max_price = request.GET.get("max_price", "").strip()

    if kind:
        items = items.filter(kind=kind)
    if category:
        items = items.filter(category=category)
    if campus:
        items = items.filter(campus=campus)
    if status:
        items = items.filter(status=status)
    if keyword:
        items = items.filter(
            Q(title__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(location__icontains=keyword)
        )
    if min_price:
        try:
            items = items.filter(price__gte=Decimal(min_price))
        except Exception:
            pass
    if max_price:
        try:
            items = items.filter(price__lte=Decimal(max_price))
        except Exception:
            pass

    paginator = Paginator(items, 9)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "market/item_list.html",
        {
            "page_obj": page_obj,
            "items": page_obj.object_list,
            "filters": {
                "kind": kind,
                "category": category,
                "campus": campus,
                "status": status,
                "q": keyword,
                "min_price": min_price,
                "max_price": max_price,
            },
            "kind_choices": Item.Kind.choices,
            "category_choices": Item.Category.choices,
            "campus_choices": Item.Campus.choices,
            "status_choices": (
                Item.Status.choices
                if is_admin
                else [
                    (value, label)
                    for value, label in Item.Status.choices
                    if value
                    not in {
                        Item.Status.PENDING,
                        Item.Status.REJECTED,
                        Item.Status.REMOVED,
                    }
                ]
            ),
        },
    )


def item_detail(request, pk):
    item = get_object_or_404(Item.objects.select_related("publisher"), pk=pk)
    is_admin = request.user.is_authenticated and request.user.is_platform_admin
    is_owner = request.user.is_authenticated and request.user == item.publisher

    if item.status == Item.Status.REMOVED and not (is_admin or is_owner):
        raise Http404("该帖子已下架。")
    if item.status in {Item.Status.PENDING, Item.Status.REJECTED} and not (
        is_admin or is_owner
    ):
        raise Http404("该信息正在审核中。")

    if is_admin or is_owner:
        claims = item.claims.select_related("claimant", "reviewer")
        orders = item.orders.select_related("buyer", "seller")
    elif request.user.is_authenticated:
        claims = item.claims.filter(claimant=request.user).select_related("reviewer")
        orders = item.orders.filter(buyer=request.user).select_related("buyer", "seller")
    else:
        claims = item.claims.none()
        orders = item.orders.none()

    report_form = ReportForm()
    claim_form = ClaimForm()

    return render(
        request,
        "market/item_detail.html",
        {
            "item": item,
            "claims": claims,
            "orders": orders,
            "claim_form": claim_form,
            "report_form": report_form,
            "is_admin": is_admin,
            "is_owner": is_owner,
            "can_claim": request.user.is_authenticated
            and item.can_claim
            and request.user != item.publisher
            and not claims.filter(
                claimant=request.user, status=ClaimApplication.Status.PENDING
            ).exists(),
            "can_order": request.user.is_authenticated
            and item.can_order
            and request.user != item.publisher,
        },
    )


@login_required
def item_create(request):
    if request.method == "POST":
        form = ItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            item.publisher = request.user
            item.status = Item.Status.PENDING
            item.save()
            notify(
                request.user,
                Notification.Kind.ITEM,
                "发布已提交审核",
                f"你发布的《{item.title}》已提交，管理员审核通过后将公开展示。",
                f"/items/{item.pk}/",
            )
            log_action(request.user, "submit_item", item, "提交发布审核")
            messages.success(
                request, "发布成功，信息已进入审核队列，通过后将自动公开。"
            )
            return redirect("item_my")
    else:
        form = ItemForm()
    return render(request, "market/item_form.html", {"form": form})


@login_required
def item_my(request):
    items = request.user.items.select_related("publisher").annotate(
        claim_count=Count("claims"), order_count=Count("orders")
    )
    return render(request, "market/item_my.html", {"items": items})


@login_required
def item_close(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.user != item.publisher and not request.user.is_platform_admin:
        messages.error(request, "只能关闭自己发布的信息。")
        return redirect("item_detail", pk=pk)

    if item.status in {Item.Status.CLAIMED, Item.Status.SOLD, Item.Status.REMOVED}:
        messages.error(request, "当前状态不能关闭。")
    else:
        item.status = Item.Status.CLOSED
        item.save(update_fields=["status", "updated_at"])
        messages.success(request, "信息已关闭。")
    return redirect("item_detail", pk=pk)


@login_required
@require_POST
def item_resubmit(request, pk):
    item = get_object_or_404(Item, pk=pk)
    if request.user != item.publisher and not request.user.is_platform_admin:
        messages.error(request, "只能重新提交自己发布的信息。")
        return redirect("item_detail", pk=pk)

    if item.status != Item.Status.REJECTED:
        messages.error(request, "只有审核未通过的信息可以重新提交。")
        return redirect("item_detail", pk=pk)

    item.status = Item.Status.PENDING
    item.review_note = ""
    item.reviewer = None
    item.reviewed_at = None
    item.save(
        update_fields=["status", "review_note", "reviewer", "reviewed_at", "updated_at"]
    )
    log_action(request.user, "resubmit_item", item, "重新提交审核")
    messages.success(request, "已重新提交审核，请等待管理员处理。")
    return redirect("item_detail", pk=item.pk)


@login_required
def claim_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if not item.can_claim or request.user == item.publisher:
        messages.error(request, "当前信息不能提交认领申请。")
        return redirect("item_detail", pk=item.pk)

    if request.method == "POST":
        form = ClaimForm(request.POST)
        if form.is_valid():
            if ClaimApplication.objects.filter(
                item=item, claimant=request.user, status=ClaimApplication.Status.PENDING
            ).exists():
                messages.warning(request, "你已有一条待审核的认领申请。")
                return redirect("item_detail", pk=item.pk)

            claim = form.save(commit=False)
            claim.item = item
            claim.claimant = request.user
            claim.status = ClaimApplication.Status.PENDING
            claim.save()
            log_action(request.user, "create_claim", claim, "提交认领申请")
            messages.success(request, "认领申请已提交，等待发布人审核。")
            return redirect("item_detail", pk=item.pk)
    else:
        form = ClaimForm()

    return render(
        request,
        "market/claim_form.html",
        {"form": form, "item": item},
    )


@login_required
def claim_action(request, pk, action):
    claim = get_object_or_404(
        ClaimApplication.objects.select_related("item"), pk=pk
    )
    is_owner = request.user == claim.item.publisher
    is_admin = request.user.is_platform_admin

    if action == "cancel":
        if request.user != claim.claimant:
            messages.error(request, "只能撤销自己的认领申请。")
            return redirect("item_detail", pk=claim.item_id)
    elif not (is_owner or is_admin):
        messages.error(request, "只有发布人或管理员可以审核认领申请。")
        return redirect("item_detail", pk=claim.item_id)

    if request.method != "POST":
        return redirect("item_detail", pk=claim.item_id)

    note = request.POST.get("note", "").strip()
    try:
        if action == "approve":
            approve_claim(claim, request.user, note)
            messages.success(request, "认领申请已通过，帖子状态已更新为已认领。")
        elif action == "reject":
            reject_claim(claim, request.user, note)
            messages.success(request, "认领申请已驳回。")
        elif action == "cancel":
            cancel_claim(claim, request.user)
            messages.success(request, "认领申请已撤销。")
        else:
            messages.error(request, "不支持的操作。")
    except ValueError as exc:
        messages.error(request, str(exc))

    return redirect("item_detail", pk=claim.item_id)


@login_required
def order_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id, kind=Item.Kind.SALE)
    if request.method == "POST":
        form = OrderForm(request.POST)
        if form.is_valid():
            try:
                order = create_order(
                    item,
                    request.user,
                    form.cleaned_data["contact"],
                    form.cleaned_data.get("address", ""),
                    form.cleaned_data.get("remark", ""),
                )
                messages.success(request, "订单已创建，请按页面提示完成后续状态流转。")
                return redirect("order_detail", pk=order.pk)
            except ValueError as exc:
                messages.error(request, str(exc))
    else:
        form = OrderForm(initial={"contact": request.user.phone})
    return render(
        request,
        "market/order_form.html",
        {"form": form, "item": item},
    )


@login_required
def order_list(request):
    orders = TradeOrder.objects.select_related("item", "buyer", "seller").filter(
        Q(buyer=request.user) | Q(seller=request.user)
    )
    return render(request, "market/order_list.html", {"orders": orders})


@login_required
def order_detail(request, pk):
    order = get_object_or_404(
        TradeOrder.objects.select_related("item", "buyer", "seller"), pk=pk
    )
    if request.user not in {order.buyer, order.seller} and not request.user.is_platform_admin:
        messages.error(request, "无权查看该订单。")
        return redirect("order_list")
    return render(request, "market/order_detail.html", {"order": order})


@login_required
def order_action(request, pk, action):
    order = get_object_or_404(TradeOrder, pk=pk)
    if request.user not in {order.buyer, order.seller} and not request.user.is_platform_admin:
        messages.error(request, "无权操作该订单。")
        return redirect("order_detail", pk=pk)

    if request.method != "POST":
        return redirect("order_detail", pk=pk)

    note = request.POST.get("note", "").strip()
    try:
        transition_order(order, action, request.user, note)
        messages.success(request, "订单状态已更新。")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("order_detail", pk=pk)


@login_required
def report_create(request, item_id):
    item = get_object_or_404(Item, pk=item_id)
    if request.method == "POST":
        form = ReportForm(request.POST)
        if form.is_valid():
            if Report.objects.filter(
                reporter=request.user, item=item, status=Report.Status.PENDING
            ).exists():
                messages.warning(request, "你已经提交过待处理举报，请等待管理员审核。")
                return redirect("item_detail", pk=item.pk)

            report = form.save(commit=False)
            report.reporter = request.user
            report.target_type = Report.TargetType.ITEM
            report.item = item
            report.reported_user = item.publisher
            report.save()
            messages.success(request, "举报已提交，管理员将尽快审核。")
            return redirect("item_detail", pk=item.pk)
    else:
        form = ReportForm()
    return render(
        request,
        "market/report_form.html",
        {"form": form, "item": item},
    )


@login_required
def moderation(request):
    if not request.user.is_platform_admin:
        messages.error(request, "仅管理员可访问审核后台。")
        return redirect("home")

    if request.method == "POST":
        if request.POST.get("item_id"):
            item = get_object_or_404(Item, pk=request.POST.get("item_id"))
            action = request.POST.get("action")
            note = request.POST.get("note", "").strip()
            try:
                if action == "approve_item":
                    approve_item(item, request.user, note)
                    messages.success(request, "信息已通过审核，现已公开展示。")
                elif action == "reject_item":
                    reject_item(item, request.user, note)
                    messages.success(request, "信息已驳回，发布人已收到站内信。")
                else:
                    messages.error(request, "不支持的审核操作。")
            except ValueError as exc:
                messages.error(request, str(exc))
            return redirect("moderation")

        report_id = request.POST.get("report_id")
        report = get_object_or_404(Report, pk=report_id)
        form = ModerationForm(request.POST)
        if form.is_valid():
            try:
                handle_report(
                    report,
                    request.user,
                    form.cleaned_data["action"],
                    form.cleaned_data.get("note", ""),
                )
                messages.success(request, "举报已处理。")
            except ValueError as exc:
                messages.error(request, str(exc))
        else:
            messages.error(request, "请检查处理表单。")
        return redirect("moderation")

    pending_items = Item.objects.filter(status=Item.Status.PENDING).select_related(
        "publisher"
    )
    pending_reports = Report.objects.filter(
        status=Report.Status.PENDING
    ).select_related("reporter", "item", "reported_user", "handler")
    handled_reports = Report.objects.exclude(
        status=Report.Status.PENDING
    ).select_related("reporter", "item", "reported_user", "handler")[:20]
    form = ModerationForm()
    return render(
        request,
        "market/moderation.html",
        {
            "pending_items": pending_items,
            "pending_reports": pending_reports,
            "handled_reports": handled_reports,
            "form": form,
        },
    )


@login_required
def dashboard(request):
    if not request.user.is_platform_admin:
        messages.error(request, "仅管理员可查看数据看板。")
        return redirect("home")

    today = timezone.localdate()
    start_date = today - timedelta(days=13)

    daily_rows = (
        Item.objects.filter(created_at__gte=_day_start(start_date))
        .values_list("created_at", flat=True)
    )
    daily_map = {}
    for created_at in daily_rows:
        key = timezone.localtime(created_at).date()
        daily_map[key] = daily_map.get(key, 0) + 1
    daily_data = []
    for offset in range(13, -1, -1):
        day = today - timedelta(days=offset)
        daily_data.append(
            {"date": day.strftime("%m-%d"), "count": daily_map.get(day, 0)}
        )

    claim_total = ClaimApplication.objects.count()
    claim_approved = ClaimApplication.objects.filter(
        status=ClaimApplication.Status.APPROVED
    ).count()
    completed_orders = TradeOrder.objects.filter(
        status=TradeOrder.Status.COMPLETED
    )
    gmv = completed_orders.aggregate(total=Sum("price"))["total"] or Decimal("0")

    stats = {
        "users": User.objects.count(),
        "banned_users": User.objects.filter(is_banned=True).count(),
        "items": Item.objects.count(),
        "active_items": Item.objects.filter(status=Item.Status.ACTIVE).count(),
        "claims": claim_total,
        "claim_success_rate": (
            round(claim_approved * 100 / claim_total, 1) if claim_total else 0
        ),
        "orders": TradeOrder.objects.count(),
        "completed_orders": completed_orders.count(),
        "gmv": gmv,
        "pending_reports": Report.objects.filter(
            status=Report.Status.PENDING
        ).count(),
        "pending_items": Item.objects.filter(status=Item.Status.PENDING).count(),
    }
    recent_logs = AuditLog.objects.select_related("actor")[:10]
    max_count = max((day["count"] for day in daily_data), default=1) or 1
    return render(
        request,
        "market/dashboard.html",
        {
            "stats": stats,
            "daily_data": daily_data,
            "max_count": max_count,
            "recent_logs": recent_logs,
        },
    )


@login_required
def notification_list(request):
    notifications = request.user.notifications.all()[:50]
    unread_count = request.user.notifications.filter(is_read=False).count()
    return render(
        request,
        "market/notifications.html",
        {"notifications": notifications, "unread_count": unread_count},
    )


@login_required
def notification_open(request, pk):
    notification = get_object_or_404(
        Notification, pk=pk, recipient=request.user
    )
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])

    link = notification.link
    if link.startswith("/"):
        return redirect(link)
    return redirect("notification_list")


@login_required
@require_POST
def notification_read_all(request):
    request.user.notifications.filter(is_read=False).update(
        is_read=True, read_at=timezone.now()
    )
    messages.success(request, "已将全部站内信标记为已读。")
    return redirect("notification_list")


def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "注册成功，欢迎使用校园平台。")
            return redirect("home")
    else:
        form = UserRegisterForm()
    return render(request, "registration/register.html", {"form": form})
