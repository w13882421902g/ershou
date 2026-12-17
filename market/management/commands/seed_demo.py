from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from market.models import (
    ClaimApplication,
    Item,
    Notification,
    Report,
    TradeOrder,
    User,
)


class Command(BaseCommand):
    help = "初始化校园失物招领与二手交易平台的演示数据。"

    def handle(self, *args, **options):
        now = timezone.now()

        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "role": User.Role.ADMIN,
                "campus": Item.Campus.MAIN,
                "phone": "13800000000",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password("Admin@123456")
            admin.save()

        student1, _ = User.objects.get_or_create(
            username="student1",
            defaults={
                "role": User.Role.STUDENT,
                "campus": Item.Campus.MAIN,
                "phone": "13800000001",
            },
        )
        student1.set_password("Student@123456")
        student1.save()

        student2, _ = User.objects.get_or_create(
            username="student2",
            defaults={
                "role": User.Role.STUDENT,
                "campus": Item.Campus.EAST,
                "phone": "13800000002",
            },
        )
        student2.set_password("Student@123456")
        student2.save()

        student3, _ = User.objects.get_or_create(
            username="student3",
            defaults={
                "role": User.Role.STUDENT,
                "campus": Item.Campus.SOUTH,
                "phone": "13800000003",
            },
        )
        student3.set_password("Student@123456")
        student3.save()

        item_data = [
            {
                "title": "丢失黑色 iPhone 手机",
                "kind": Item.Kind.LOST,
                "category": Item.Category.ELECTRONICS,
                "campus": Item.Campus.MAIN,
                "location": "图书馆三楼自习区",
                "event_time": now - timezone.timedelta(hours=5),
                "description": "手机壳为深蓝色，锁屏壁纸是校园风景，丢失时电量约 40%。",
                "contact": "微信 student1",
                "status": Item.Status.ACTIVE,
            },
            {
                "title": "捡到一张校园卡",
                "kind": Item.Kind.FOUND,
                "category": Item.Category.CARD,
                "campus": Item.Campus.EAST,
                "location": "东校区食堂门口",
                "event_time": now - timezone.timedelta(hours=2),
                "description": "卡片为普通校园卡，已交至食堂服务台，可凭身份信息认领。",
                "contact": "电话 13800000002",
                "status": Item.Status.ACTIVE,
            },
            {
                "title": "高等数学教材（第七版）",
                "kind": Item.Kind.SALE,
                "category": Item.Category.BOOKS,
                "campus": Item.Campus.MAIN,
                "location": "主校区图书馆门口",
                "price": Decimal("18.00"),
                "description": "有少量笔记，不影响使用，适合大一新生。",
                "contact": "微信 student1",
                "status": Item.Status.ACTIVE,
            },
            {
                "title": "二手山地自行车",
                "kind": Item.Kind.SALE,
                "category": Item.Category.DAILY,
                "campus": Item.Campus.EAST,
                "location": "东校区宿舍 3 号楼",
                "price": Decimal("320.00"),
                "description": "变速正常，刚换过刹车皮，适合校内通勤。",
                "contact": "电话 13800000002",
                "status": Item.Status.RESERVED,
            },
            {
                "title": "无线蓝牙耳机",
                "kind": Item.Kind.SALE,
                "category": Item.Category.ELECTRONICS,
                "campus": Item.Campus.SOUTH,
                "location": "南校区快递站",
                "price": Decimal("89.00"),
                "description": "使用半年，续航正常，配件齐全。",
                "contact": "微信 student3",
                "status": Item.Status.SOLD,
            },
            {
                "title": "丢失学生卡和钥匙串",
                "kind": Item.Kind.LOST,
                "category": Item.Category.CARD,
                "campus": Item.Campus.SOUTH,
                "location": "南校区篮球场",
                "event_time": now - timezone.timedelta(days=1),
                "description": "钥匙串上有一个黄色小熊挂件，找回后可请喝奶茶。",
                "contact": "电话 13800000003",
                "status": Item.Status.CLAIMED,
            },
            {
                "title": "捡到一把黑色折叠伞",
                "kind": Item.Kind.FOUND,
                "category": Item.Category.DAILY,
                "campus": Item.Campus.MAIN,
                "location": "教学楼 B 座大厅",
                "event_time": now - timezone.timedelta(days=2),
                "description": "伞柄有磨损，放在 B 座保安室。",
                "contact": "微信 student1",
                "status": Item.Status.ACTIVE,
            },
            {
                "title": "低价全新护肤套装（疑似虚假宣传）",
                "kind": Item.Kind.SALE,
                "category": Item.Category.OTHER,
                "campus": Item.Campus.EAST,
                "location": "线上交易",
                "price": Decimal("9.90"),
                "description": "声称治疗多种皮肤问题，价格异常低。",
                "contact": "未知账号",
                "status": Item.Status.REMOVED,
            },
            {
                "title": "考研英语真题（九成新）",
                "kind": Item.Kind.SALE,
                "category": Item.Category.BOOKS,
                "campus": Item.Campus.MAIN,
                "location": "主校区宿舍 5 号楼",
                "price": Decimal("25.00"),
                "description": "只做过两套，其余全新，含答案解析，可当面验书。",
                "contact": "微信 student2",
                "status": Item.Status.PENDING,
            },
            {
                "title": "代写课程作业服务（违规示例）",
                "kind": Item.Kind.SALE,
                "category": Item.Category.OTHER,
                "campus": Item.Campus.EAST,
                "location": "线上",
                "price": Decimal("50.00"),
                "description": "可代写各类课程论文与作业，按字数收费。",
                "contact": "微信 unknown",
                "status": Item.Status.REJECTED,
                "reviewer": admin,
                "review_note": "涉及代写服务，违反学术诚信规范，不予发布。",
                "reviewed_at": now - timezone.timedelta(days=3),
            },
            {
                "title": "捡到一副白色无线耳机",
                "kind": Item.Kind.FOUND,
                "category": Item.Category.ELECTRONICS,
                "campus": Item.Campus.SOUTH,
                "location": "南校区图书馆二楼",
                "event_time": now - timezone.timedelta(hours=8),
                "description": "充电盒有轻微划痕，已交至图书馆前台，可描述耳机特征认领。",
                "contact": "电话 13800000001",
                "status": Item.Status.ACTIVE,
            },
        ]

        items = []
        for index, data in enumerate(item_data, start=1):
            item, _ = Item.objects.update_or_create(
                title=data["title"],
                defaults={**data, "publisher": student1 if index % 2 else student2},
            )
            items.append(item)

        phone, card, book, bike, earbuds, lost_card, umbrella, bad_item, pending_item, rejected_item, extra_earbuds = items

        ClaimApplication.objects.get_or_create(
            item=phone,
            claimant=student2,
            defaults={
                "message": "手机是我丢失的，锁屏壁纸和手机壳颜色一致，可提供购买记录。",
                "contact": "微信 student2",
                "status": ClaimApplication.Status.PENDING,
            },
        )

        approved_claim, _ = ClaimApplication.objects.get_or_create(
            item=lost_card,
            claimant=student3,
            defaults={
                "message": "钥匙串上的黄色小熊是我的，校园卡姓名可现场核对。",
                "contact": "电话 13800000003",
                "status": ClaimApplication.Status.APPROVED,
                "reviewer": student1,
                "review_note": "信息核对一致，已完成认领。",
                "reviewed_at": now - timezone.timedelta(hours=20),
            },
        )

        TradeOrder.objects.get_or_create(
            item=bike,
            buyer=student3,
            seller=student2,
            defaults={
                "price": bike.price,
                "contact": "电话 13800000003",
                "address": "东校区宿舍 3 号楼",
                "remark": "已约定周末看车。",
                "status": TradeOrder.Status.PENDING,
            },
        )

        completed_order, _ = TradeOrder.objects.get_or_create(
            item=earbuds,
            buyer=student2,
            seller=student3,
            defaults={
                "price": earbuds.price,
                "contact": "微信 student2",
                "address": "南校区快递站",
                "remark": "线下当面交易。",
                "status": TradeOrder.Status.COMPLETED,
                "paid_at": now - timezone.timedelta(days=2),
                "shipped_at": now - timezone.timedelta(days=2),
                "completed_at": now - timezone.timedelta(days=1),
            },
        )

        Report.objects.get_or_create(
            item=bad_item,
            reporter=student3,
            defaults={
                "target_type": Report.TargetType.ITEM,
                "reported_user": bad_item.publisher,
                "reason": Report.Reason.FRAUD,
                "description": "商品描述夸大功效，且要求脱离平台转账，疑似欺诈。",
                "status": Report.Status.RESOLVED,
                "handler": admin,
                "handle_note": "核实后下架。",
                "handled_at": now - timezone.timedelta(hours=8),
            },
        )

        Report.objects.get_or_create(
            item=book,
            reporter=student3,
            defaults={
                "target_type": Report.TargetType.ITEM,
                "reported_user": book.publisher,
                "reason": Report.Reason.SPAM,
                "description": "该信息重复发布多次。",
                "status": Report.Status.PENDING,
            },
        )

        Notification.objects.get_or_create(
            recipient=student1,
            title="发布审核通过",
            defaults={
                "kind": Notification.Kind.ITEM,
                "content": f"你发布的《{book.title}》已通过审核，现已公开展示。",
                "link": f"/items/{book.pk}/",
                "created_at": now - timezone.timedelta(hours=6),
            },
        )
        Notification.objects.get_or_create(
            recipient=student3,
            title="认领申请已通过",
            defaults={
                "kind": Notification.Kind.CLAIM,
                "content": f"你对《{lost_card.title}》的认领申请已通过，请尽快与发布人联系完成交接。",
                "link": f"/items/{lost_card.pk}/",
                "created_at": now - timezone.timedelta(hours=20),
            },
        )
        Notification.objects.get_or_create(
            recipient=admin,
            title="有新的待审核信息",
            defaults={
                "kind": Notification.Kind.ITEM,
                "content": f"《{pending_item.title}》等待审核。",
                "link": "/moderation/",
            },
        )
        Notification.objects.get_or_create(
            recipient=student2,
            title="订单#{}：买家已付款".format(completed_order.pk),
            defaults={
                "kind": Notification.Kind.ORDER,
                "content": f"《{earbuds.title}》订单已完成，交易金额 ¥{earbuds.price}。",
                "link": f"/orders/{completed_order.pk}/",
                "is_read": True,
                "created_at": now - timezone.timedelta(days=1),
            },
        )

        self.stdout.write(self.style.SUCCESS("演示数据初始化完成。"))
        self.stdout.write("管理员：admin / Admin@123456")
        self.stdout.write("学生：student1、student2、student3 / Student@123456")
