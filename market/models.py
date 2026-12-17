from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    class Role(models.TextChoices):
        STUDENT = "student", "学生"
        ADMIN = "admin", "管理员"

    role = models.CharField(
        "角色", max_length=20, choices=Role.choices, default=Role.STUDENT
    )
    campus = models.CharField("校区", max_length=50, blank=True)
    phone = models.CharField("联系方式", max_length=20, blank=True)
    is_banned = models.BooleanField("是否封禁", default=False)
    ban_reason = models.CharField("封禁原因", max_length=200, blank=True)

    class Meta:
        verbose_name = "用户"
        verbose_name_plural = "用户"

    @property
    def is_platform_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN


class Item(models.Model):
    class Kind(models.TextChoices):
        LOST = "lost", "寻物启事"
        FOUND = "found", "招领启事"
        SALE = "sale", "二手商品"

    class Category(models.TextChoices):
        ELECTRONICS = "electronics", "数码电子"
        BOOKS = "books", "图书教材"
        CLOTHING = "clothing", "服饰鞋包"
        DAILY = "daily", "生活用品"
        CARD = "card", "证件卡片"
        OTHER = "other", "其他"

    class Campus(models.TextChoices):
        MAIN = "main", "主校区"
        EAST = "east", "东校区"
        SOUTH = "south", "南校区"
        OTHER = "other", "其他校区"

    class Status(models.TextChoices):
        PENDING = "pending", "待审核"
        ACTIVE = "active", "进行中"
        RESERVED = "reserved", "已预订"
        CLAIMED = "claimed", "已认领"
        SOLD = "sold", "已售出"
        REJECTED = "rejected", "审核未通过"
        REMOVED = "removed", "已下架"
        CLOSED = "closed", "已关闭"

    publisher = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="items", verbose_name="发布人"
    )
    kind = models.CharField("类型", max_length=20, choices=Kind.choices)
    title = models.CharField("标题", max_length=100)
    description = models.TextField("详细描述")
    category = models.CharField(
        "分类", max_length=30, choices=Category.choices, default=Category.OTHER
    )
    campus = models.CharField(
        "校区", max_length=20, choices=Campus.choices, default=Campus.MAIN
    )
    location = models.CharField("地点", max_length=100, blank=True)
    event_time = models.DateTimeField(
        "丢失/拾取时间", null=True, blank=True, help_text="寻物或招领时填写"
    )
    price = models.DecimalField(
        "价格", max_digits=10, decimal_places=2, null=True, blank=True
    )
    image = models.ImageField("图片", upload_to="items/", blank=True, null=True)
    contact = models.CharField("联系方式", max_length=100)
    status = models.CharField(
        "状态", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_items",
        verbose_name="审核人",
    )
    review_note = models.CharField("审核备注", max_length=200, blank=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    created_at = models.DateTimeField("发布时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        verbose_name = "物品/帖子"
        verbose_name_plural = "物品/帖子"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_kind_display()} - {self.title}"

    @property
    def is_public_active(self):
        return self.status in {self.Status.ACTIVE, self.Status.RESERVED}

    @property
    def can_claim(self):
        return (
            self.kind in {self.Kind.LOST, self.Kind.FOUND}
            and self.status == self.Status.ACTIVE
        )

    @property
    def can_order(self):
        return self.kind == self.Kind.SALE and self.status == self.Status.ACTIVE


class ClaimApplication(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已驳回"
        CANCELLED = "cancelled", "已撤销"

    item = models.ForeignKey(
        Item, on_delete=models.CASCADE, related_name="claims", verbose_name="关联帖子"
    )
    claimant = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="claims", verbose_name="申请人"
    )
    message = models.TextField("认领说明")
    contact = models.CharField("联系方式", max_length=100)
    status = models.CharField(
        "状态", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    reviewer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_claims",
        verbose_name="审核人",
    )
    review_note = models.CharField("审核备注", max_length=200, blank=True)
    created_at = models.DateTimeField("申请时间", auto_now_add=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)

    class Meta:
        verbose_name = "认领申请"
        verbose_name_plural = "认领申请"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.claimant.username} 申请 {self.item.title}"


class TradeOrder(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "待付款"
        PAID = "paid", "已付款"
        SHIPPED = "shipped", "已发货"
        COMPLETED = "completed", "已完成"
        CANCELLED = "cancelled", "已取消"

    item = models.ForeignKey(
        Item, on_delete=models.PROTECT, related_name="orders", verbose_name="商品"
    )
    buyer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="buy_orders", verbose_name="买家"
    )
    seller = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="sell_orders", verbose_name="卖家"
    )
    price = models.DecimalField("成交价格", max_digits=10, decimal_places=2)
    contact = models.CharField("联系方式", max_length=100)
    address = models.CharField("交易地点/地址", max_length=200, blank=True)
    remark = models.TextField("订单备注", blank=True)
    status = models.CharField(
        "状态", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    cancel_reason = models.CharField("取消原因", max_length=200, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    paid_at = models.DateTimeField("付款时间", null=True, blank=True)
    shipped_at = models.DateTimeField("发货时间", null=True, blank=True)
    completed_at = models.DateTimeField("完成时间", null=True, blank=True)
    cancelled_at = models.DateTimeField("取消时间", null=True, blank=True)

    class Meta:
        verbose_name = "交易订单"
        verbose_name_plural = "交易订单"
        ordering = ["-created_at"]

    def __str__(self):
        return f"订单#{self.pk} - {self.item.title}"


class Report(models.Model):
    class TargetType(models.TextChoices):
        ITEM = "item", "帖子"
        ORDER = "order", "订单"
        USER = "user", "用户"

    class Reason(models.TextChoices):
        FRAUD = "fraud", "欺诈/虚假信息"
        ILLEGAL = "illegal", "违禁/违规物品"
        SPAM = "spam", "广告/骚扰"
        ABUSE = "abuse", "辱骂/不当行为"
        OTHER = "other", "其他"

    class Status(models.TextChoices):
        PENDING = "pending", "待处理"
        RESOLVED = "resolved", "已处理"
        REJECTED = "rejected", "已驳回"

    reporter = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="reports", verbose_name="举报人"
    )
    target_type = models.CharField(
        "举报对象", max_length=20, choices=TargetType.choices, default=TargetType.ITEM
    )
    item = models.ForeignKey(
        Item,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reports",
        verbose_name="关联帖子",
    )
    order = models.ForeignKey(
        TradeOrder,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reports",
        verbose_name="关联订单",
    )
    reported_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reported_records",
        verbose_name="被举报用户",
    )
    reason = models.CharField("举报原因", max_length=30, choices=Reason.choices)
    description = models.TextField("问题描述")
    status = models.CharField(
        "处理状态", max_length=20, choices=Status.choices, default=Status.PENDING
    )
    handler = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="handled_reports",
        verbose_name="处理人",
    )
    handle_note = models.CharField("处理备注", max_length=200, blank=True)
    created_at = models.DateTimeField("举报时间", auto_now_add=True)
    handled_at = models.DateTimeField("处理时间", null=True, blank=True)

    class Meta:
        verbose_name = "举报记录"
        verbose_name_plural = "举报记录"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_reason_display()} - {self.get_target_type_display()}"


class Notification(models.Model):
    class Kind(models.TextChoices):
        SYSTEM = "system", "系统通知"
        ITEM = "item", "发布审核"
        CLAIM = "claim", "认领进度"
        ORDER = "order", "交易进度"
        REPORT = "report", "举报处理"

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="接收人",
    )
    kind = models.CharField(
        "类型", max_length=20, choices=Kind.choices, default=Kind.SYSTEM
    )
    title = models.CharField("标题", max_length=100)
    content = models.TextField("内容", blank=True)
    link = models.CharField("跳转地址", max_length=200, blank=True)
    is_read = models.BooleanField("是否已读", default=False)
    created_at = models.DateTimeField("发送时间", auto_now_add=True)
    read_at = models.DateTimeField("阅读时间", null=True, blank=True)

    class Meta:
        verbose_name = "站内信"
        verbose_name_plural = "站内信"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient.username} - {self.title}"


class AuditLog(models.Model):
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        verbose_name="操作人",
    )
    action = models.CharField("操作", max_length=50)
    target_type = models.CharField("对象类型", max_length=30)
    target_id = models.PositiveIntegerField("对象ID", null=True, blank=True)
    detail = models.TextField("操作详情", blank=True)
    created_at = models.DateTimeField("时间", auto_now_add=True)

    class Meta:
        verbose_name = "操作日志"
        verbose_name_plural = "操作日志"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.actor} {self.action} {self.target_type}:{self.target_id}"
