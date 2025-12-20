from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from PIL import Image  # Библиотека для обработки изображений
import uuid
import datetime

# --- МАГАЗИН И УКРАШЕНИЯ ---
class ShopItem(models.Model):
    ITEM_TYPES = (('frame', 'Рамка'), ('color', 'Цвет ника'))
    name = models.CharField(max_length=100)
    item_type = models.CharField(max_length=10, choices=ITEM_TYPES)
    image = models.ImageField(upload_to='shop_items/', blank=True, null=True) # Для рамок
    css_value = models.CharField(max_length=200, blank=True, null=True) # Для цветов (код цвета или градиент)
    price = models.IntegerField(default=100)

    def __str__(self):
        return self.name

class UserPurchase(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchases')
    item = models.ForeignKey(ShopItem, on_delete=models.CASCADE)
    purchased_at = models.DateTimeField(auto_now_add=True)

class Role(models.Model):
    name = models.CharField(max_length=50)
    glow_color = models.CharField(max_length=20, default='#ffffff')
    gradient_css = models.CharField(max_length=100, blank=True, null=True)
    
    def __str__(self):
        return self.name

# --- ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ ---
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    
    # Медиа
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    banner = models.ImageField(upload_to='banners/', blank=True, null=True)
    wallpaper = models.ImageField(upload_to='wallpapers/', blank=True, null=True)
    
    # Инфо
    display_name = models.CharField(max_length=50, blank=True)
    bio = models.TextField(max_length=200, blank=True)
    is_verified = models.BooleanField(default=False)
    last_seen = models.DateTimeField(default=timezone.now)
    
    # Экономика
    balance = models.IntegerField(default=0)
    last_bonus_date = models.DateField(null=True, blank=True)
    
    # Украшения
    active_frame = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='frame_users')
    active_name_color = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='color_users')
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True)

    def is_online(self):
        return self.last_seen >= timezone.now() - datetime.timedelta(minutes=5)

    @property
    def message_glow_color(self):
        return self.role.glow_color if self.role else None

    def __str__(self):
        return self.user.username

    # АВТОМАТИЧЕСКОЕ СЖАТИЕ КАРТИНОК
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        # 1. Сжимаем Аватарку
        if self.avatar:
            try:
                img = Image.open(self.avatar.path)
                if img.height > 300 or img.width > 300:
                    output_size = (300, 300)
                    img.thumbnail(output_size)
                    img.save(self.avatar.path, quality=85, optimize=True)
            except Exception:
                pass

        # 2. Сжимаем Баннер
        if self.banner:
            try:
                img = Image.open(self.banner.path)
                if img.height > 600 or img.width > 1000:
                    output_size = (1000, 600)
                    img.thumbnail(output_size)
                    img.save(self.banner.path, quality=85, optimize=True)
            except Exception:
                pass

# --- ПОДАРКИ ---
class GiftItem(models.Model):
    name = models.CharField(max_length=100)
    image = models.ImageField(upload_to='gifts/')
    price = models.IntegerField()
    glow_color = models.CharField(max_length=20, default='transparent')
    is_mystery_box = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    
    def __str__(self):
        return self.name

class UserGift(models.Model):
    item = models.ForeignKey(GiftItem, on_delete=models.CASCADE)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_gifts')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_gifts')
    message = models.TextField(blank=True, null=True) # Текст открытки
    is_pinned = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

# --- ЧАТЫ И ГРУППЫ ---
class Room(models.Model):
    name = models.CharField(max_length=100)
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_rooms')
    members = models.ManyToManyField(User, related_name='rooms')
    avatar = models.ImageField(upload_to='room_avatars/', blank=True, null=True)
    invite_token = models.UUIDField(default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages', null=True, blank=True)
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    
    content = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='chat_images/', blank=True, null=True)
    audio = models.FileField(upload_to='chat_audio/', blank=True, null=True)
    
    # ВОТ ЗДЕСЬ БЫЛА ОШИБКА. Добавил related_name='gift_messages', чтобы не было конфликта
    gift = models.ForeignKey(UserGift, on_delete=models.SET_NULL, null=True, blank=True, related_name='gift_messages')
    
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)

    def __str__(self):
        return f"Msg from {self.sender}"

class MessageReaction(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    emoji = models.CharField(max_length=10)

# --- УВЕДОМЛЕНИЯ И ТРАНЗАКЦИИ ---
class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=20) 
    content = models.TextField()
    related_room = models.ForeignKey(Room, on_delete=models.SET_NULL, null=True, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.IntegerField()
    description = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

class GlobalAnnouncement(models.Model):
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)