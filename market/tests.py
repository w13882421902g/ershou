from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import ClaimApplication, Item, Notification, Report, TradeOrder, User


class PlatformFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def test_public_pages_render(self):
        urls = [
            reverse("home"),
            reverse("item_list"),
            reverse("item_list") + "?kind=sale&q=教材",
            reverse("login"),
            reverse("register"),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_claim_approval_updates_item(self):
        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        item = Item.objects.get(title="丢失黑色 iPhone 手机")
        claim = item.claims.get(status=ClaimApplication.Status.PENDING)

        response = self.client.post(
            reverse("claim_action", args=[claim.pk, "approve"]),
            {"note": "信息核对通过"},
        )
        self.assertRedirects(response, reverse("item_detail", args=[item.pk]))

        claim.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(claim.status, ClaimApplication.Status.APPROVED)
        self.assertEqual(item.status, Item.Status.CLAIMED)

    def test_order_status_flow(self):
        order = TradeOrder.objects.get(status=TradeOrder.Status.PENDING)

        self.assertTrue(self.client.login(username="student3", password="Student@123456"))
        response = self.client.post(reverse("order_action", args=[order.pk, "pay"]))
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.Status.PAID)

        self.client.logout()
        self.assertTrue(self.client.login(username="student2", password="Student@123456"))
        response = self.client.post(reverse("order_action", args=[order.pk, "ship"]))
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        order.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.Status.SHIPPED)

        self.client.logout()
        self.assertTrue(self.client.login(username="student3", password="Student@123456"))
        response = self.client.post(reverse("order_action", args=[order.pk, "complete"]))
        self.assertRedirects(response, reverse("order_detail", args=[order.pk]))
        order.refresh_from_db()
        order.item.refresh_from_db()
        self.assertEqual(order.status, TradeOrder.Status.COMPLETED)
        self.assertEqual(order.item.status, Item.Status.SOLD)

    def test_admin_can_resolve_report_and_ban_user(self):
        self.assertTrue(self.client.login(username="admin", password="Admin@123456"))
        report = Report.objects.get(status=Report.Status.PENDING)
        item = report.item
        publisher = item.publisher

        response = self.client.post(
            reverse("moderation"),
            {
                "report_id": report.pk,
                "action": "remove_ban",
                "note": "测试处理",
            },
        )
        self.assertRedirects(response, reverse("moderation"))

        report.refresh_from_db()
        item.refresh_from_db()
        publisher.refresh_from_db()
        self.assertEqual(report.status, Report.Status.RESOLVED)
        self.assertEqual(item.status, Item.Status.REMOVED)
        self.assertTrue(publisher.is_banned)
        self.assertFalse(publisher.is_active)

    def test_authenticated_pages_render(self):
        self.assertTrue(self.client.login(username="student2", password="Student@123456"))
        item = Item.objects.get(kind=Item.Kind.SALE, status=Item.Status.ACTIVE)
        order = TradeOrder.objects.get(seller__username="student2")
        urls = [
            reverse("item_my"),
            reverse("order_list"),
            reverse("item_detail", args=[item.pk]),
            reverse("order_detail", args=[order.pk]),
            reverse("item_create"),
            reverse("order_create", args=[item.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_admin_pages_render(self):
        self.assertTrue(self.client.login(username="admin", password="Admin@123456"))
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        response = self.client.get(reverse("moderation"))
        self.assertEqual(response.status_code, 200)

    def test_student_cannot_access_dashboard(self):
        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, reverse("home"))


class ReviewAndNotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", verbosity=0)

    def _new_pending_item(self, publisher):
        return Item.objects.create(
            publisher=publisher,
            kind=Item.Kind.FOUND,
            title="待审核测试：捡到保温杯",
            description="在操场看台捡到一个灰色保温杯。",
            category=Item.Category.DAILY,
            campus=Item.Campus.MAIN,
            location="主校区操场",
            contact="微信 test",
            status=Item.Status.PENDING,
        )

    def test_pending_item_is_hidden_from_public(self):
        student1 = User.objects.get(username="student1")
        item = self._new_pending_item(student1)

        detail_url = reverse("item_detail", args=[item.pk])
        self.assertEqual(self.client.get(detail_url).status_code, 404)

        list_response = self.client.get(reverse("item_list"))
        self.assertNotContains(list_response, item.title)
        home_response = self.client.get(reverse("home"))
        self.assertNotContains(home_response, item.title)

        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        self.assertEqual(self.client.get(detail_url).status_code, 200)

    def test_admin_approves_item_and_publisher_is_notified(self):
        student1 = User.objects.get(username="student1")
        item = self._new_pending_item(student1)
        self.assertTrue(self.client.login(username="admin", password="Admin@123456"))

        response = self.client.post(
            reverse("moderation"),
            {"item_id": item.pk, "action": "approve_item", "note": "信息完整"},
        )
        self.assertRedirects(response, reverse("moderation"))

        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.ACTIVE)
        self.assertTrue(
            Notification.objects.filter(
                recipient=student1, title="发布审核通过"
            ).exists()
        )
        self.assertEqual(
            self.client.get(reverse("item_detail", args=[item.pk])).status_code, 200
        )

    def test_admin_rejects_item_and_publisher_can_resubmit(self):
        student1 = User.objects.get(username="student1")
        item = self._new_pending_item(student1)
        self.assertTrue(self.client.login(username="admin", password="Admin@123456"))
        self.client.post(
            reverse("moderation"),
            {"item_id": item.pk, "action": "reject_item", "note": "缺少物品特征"},
        )

        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.REJECTED)
        self.assertTrue(
            Notification.objects.filter(
                recipient=student1, title="发布审核未通过"
            ).exists()
        )

        self.client.logout()
        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        response = self.client.post(reverse("item_resubmit", args=[item.pk]))
        self.assertRedirects(response, reverse("item_detail", args=[item.pk]))
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.PENDING)
        self.assertEqual(item.review_note, "")

    def test_claim_review_sends_notifications(self):
        item = Item.objects.get(title="丢失黑色 iPhone 手机")
        claim = item.claims.get(status=ClaimApplication.Status.PENDING)

        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        self.client.post(
            reverse("claim_action", args=[claim.pk, "approve"]), {"note": "核对一致"}
        )

        self.assertTrue(
            Notification.objects.filter(
                recipient=claim.claimant, kind=Notification.Kind.CLAIM
            ).exists()
        )

    def test_notification_page_and_mark_all_read(self):
        student1 = User.objects.get(username="student1")
        self.assertTrue(self.client.login(username="student1", password="Student@123456"))
        self.assertGreater(
            Notification.objects.filter(recipient=student1, is_read=False).count(), 0
        )

        response = self.client.get(reverse("notification_list"))
        self.assertEqual(response.status_code, 200)

        response = self.client.post(reverse("notification_read_all"))
        self.assertRedirects(response, reverse("notification_list"))
        self.assertEqual(
            Notification.objects.filter(recipient=student1, is_read=False).count(), 0
        )

    def test_notification_open_marks_read_and_redirects(self):
        student1 = User.objects.get(username="student1")
        notification = Notification.objects.filter(
            recipient=student1, is_read=False
        ).first()
        self.assertTrue(self.client.login(username="student1", password="Student@123456"))

        response = self.client.get(reverse("notification_open", args=[notification.pk]))
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertEqual(response.status_code, 302)

    def test_home_page_renders_new_sections(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "最新发布")
        self.assertContains(response, "平台怎么用")


class LoginPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="tester", password="Test@123456", campus="主校区"
        )

    def test_login_page_uses_split_layout_with_image(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, "auth-visual")
        self.assertContains(response, "market/img/login-meme.png")
        self.assertContains(response, "欢迎回来")

    def test_login_submit_redirects_home(self):
        response = self.client.post(
            reverse("login"), {"username": "tester", "password": "Test@123456"}
        )
        self.assertRedirects(response, reverse("home"))

    def test_wrong_password_shows_error(self):
        response = self.client.post(
            reverse("login"), {"username": "tester", "password": "wrong-pass"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "auth-visual")
