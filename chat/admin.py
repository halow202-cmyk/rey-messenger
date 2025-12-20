from django.contrib import admin
from .models import (
    Profile, Room, Message, GiftItem, UserGift, 
    ShopItem, UserPurchase, Transaction, Notification, 
    GlobalAnnouncement, Role, MessageReaction
)

# Регистрация моделей в админке
admin.site.register(Profile)
admin.site.register(Room)
admin.site.register(Message)
admin.site.register(GiftItem)
admin.site.register(UserGift)
admin.site.register(ShopItem)
admin.site.register(UserPurchase)
admin.site.register(Transaction)
admin.site.register(Notification)
admin.site.register(GlobalAnnouncement)
admin.site.register(Role)
admin.site.register(MessageReaction)