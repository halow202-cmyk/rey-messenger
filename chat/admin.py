from django.contrib import admin
from .models import (
    Profile, Room, Message, Role, 
    GiftItem, UserGift, Transaction, Notification,
    ShopItem, UserPurchase, MessageReaction,
    GlobalAnnouncement, BroadcastNotification
)

# --- НАСТРОЙКИ ---
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'balance', 'is_verified', 'last_seen')
    search_fields = ('user__username', 'display_name')

class ShopItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'item_type', 'price')
    list_filter = ('item_type',)

class GiftItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'rarity', 'is_available')
    list_filter = ('rarity', 'is_available')

class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'room', 'timestamp')
    list_filter = ('timestamp',)

# --- РЕГИСТРАЦИЯ ---
admin.site.register(Profile, ProfileAdmin)
admin.site.register(Room)
admin.site.register(Message, MessageAdmin)
admin.site.register(Role)
admin.site.register(GiftItem, GiftItemAdmin)
admin.site.register(UserGift)
admin.site.register(Transaction)
admin.site.register(Notification)
admin.site.register(ShopItem, ShopItemAdmin)
admin.site.register(UserPurchase)
admin.site.register(MessageReaction)
admin.site.register(GlobalAnnouncement)
admin.site.register(BroadcastNotification)