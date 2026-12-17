from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("items/", views.item_list, name="item_list"),
    path("items/create/", views.item_create, name="item_create"),
    path("items/<int:pk>/", views.item_detail, name="item_detail"),
    path("items/<int:pk>/close/", views.item_close, name="item_close"),
    path("items/<int:pk>/resubmit/", views.item_resubmit, name="item_resubmit"),
    path("my/items/", views.item_my, name="item_my"),

    path("claims/create/<int:item_id>/", views.claim_create, name="claim_create"),
    path("claims/<int:pk>/<str:action>/", views.claim_action, name="claim_action"),

    path("orders/", views.order_list, name="order_list"),
    path("orders/create/<int:item_id>/", views.order_create, name="order_create"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/<str:action>/", views.order_action, name="order_action"),

    path("reports/create/<int:item_id>/", views.report_create, name="report_create"),
    path("moderation/", views.moderation, name="moderation"),
    path("dashboard/", views.dashboard, name="dashboard"),

    path("notifications/", views.notification_list, name="notification_list"),
    path("notifications/read-all/", views.notification_read_all, name="notification_read_all"),
    path("notifications/<int:pk>/open/", views.notification_open, name="notification_open"),

    path("register/", views.register, name="register"),
]
