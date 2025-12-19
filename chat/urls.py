from django.urls import path
from . import views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('', views.index, name='index'),
    path('api/chat_list/', views.get_chat_list, name='get_chat_list'),

    # Профиль
    path('profile/<int:user_id>/', views.profile_view, name='profile_view'),
    path('settings/', views.settings, name='settings'),
    path('settings/wallpaper/', views.upload_wallpaper, name='upload_wallpaper'),
    path('settings/banner/', views.upload_banner, name='upload_banner'), # <--- НОВОЕ
    
    # Чат
    path('chat/<int:user_id>/', views.room, name='room'),
    path('api/messages/<int:user_id>/', views.get_messages, name='get_messages'),
    path('api/send/<int:user_id>/', views.send_message, name='send_message'),
    
    # Действия
    path('api/message/delete/<int:msg_id>/', views.delete_message, name='delete_message'),
    path('api/message/edit/<int:msg_id>/', views.edit_message, name='edit_message'),
    path('api/reaction/<int:msg_id>/', views.toggle_reaction, name='toggle_reaction'),

    # Группы
    path('create_group/', views.create_group, name='create_group'),
    path('group/<int:room_id>/', views.group_room, name='group_room'),
    path('api/group_messages/<int:room_id>/', views.get_group_messages, name='get_group_messages'),
    path('api/group_send/<int:room_id>/', views.send_group_message, name='send_group_message'),
    path('group/<int:room_id>/update/', views.update_group_settings, name='update_group_settings'),
    path('group/<int:room_id>/reset_code/', views.reset_invite_code, name='reset_invite_code'),
    path('group/<int:room_id>/leave/', views.leave_group, name='leave_group'),
    path('join/', views.join_by_code, name='join_by_code'),

    # Экономика и Подарки
    path('api/claim_daily_bonus/', views.claim_daily_bonus, name='claim_daily_bonus'),
    path('api/transfer/', views.transfer_coins, name='transfer_coins'),
    
    path('shop/', views.gift_shop, name='gift_shop'),
    path('api/buy_gift/<int:gift_id>/', views.buy_gift, name='buy_gift'),
    path('api/gift/toggle/<int:gift_id>/', views.toggle_gift_visibility, name='toggle_gift_visibility'),
    path('api/gift/pin/<int:gift_id>/', views.toggle_pin_gift, name='toggle_pin_gift'),
    path('api/gift/transfer/', views.transfer_gift, name='transfer_gift'),

    # Магазин украшений
    path('shop/decorations/', views.decoration_shop, name='decoration_shop'),
    path('api/buy_decoration/<int:item_id>/', views.buy_decoration, name='buy_decoration'),

    # Остальное
    path('notifications/accept/<int:notif_id>/', views.accept_invite, name='accept_invite'),
    path('notifications/decline/<int:notif_id>/', views.decline_invite, name='decline_invite'),
    path('notifications/clear/', views.clear_notifications, name='clear_notifications'),
    path('api/notifications/mark_read/', views.mark_notifications_read, name='mark_notifications_read'),
    path('toggle_verify/<int:user_id>/', views.toggle_verification, name='toggle_verify'),

    path('register/', views.register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='chat/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
]