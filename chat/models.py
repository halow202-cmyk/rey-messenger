from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
import uuid

# --- МАГАЗИН (РАМКИ, НИКИ) ---
class ShopItem(models.Model):
    TYPES = (('frame', 'Рамка аватара'), ('color', 'Цвет никнейма'))
    name = models.CharField(max_length=100)
    item_type = models.CharField(max_length=10, choices=TYPES)
    price = models.PositiveIntegerField()
    # CSS для цвета (например: "linear-gradient(45deg, gold, red)") или путь к картинке рамки
    css_value = models.CharField(max_length=200, blank=True, null=True, help_text="CSS код для цвета")
    image = models.ImageField(upload_to='shop_items/', blank=True, null=True, help_text="Картинка для рамки")
    
    def __str__(self): return f"{self.name} ({self.price})"

class UserPurchase(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='purchases')
    item = models.ForeignKey(ShopItem, on_delete=models.CASCADE)
    is_equipped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

# --- РОЛИ ---
class Role(models.Model):
    name = models.CharField(max_length=50)
    gradient_css = models.CharField(max_length=200, default="linear-gradient(45deg, #fff, #fff)")
    icon = models.ImageField(upload_to='role_icons/', blank=True, null=True)
    def __str__(self): return self.name

# --- ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ ---
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    display_name = models.CharField(max_length=50, blank=True, null=True)
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)
    banner = models.ImageField(upload_to='banners/', blank=True, null=True)
    bio = models.TextField(max_length=150, blank=True, null=True)
    role = models.ForeignKey(Role, on_delete=models.SET_NULL, null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    balance = models.PositiveIntegerField(default=0, verbose_name="Баланс")
    last_bonus_date = models.DateField(null=True, blank=True)
    
    # НОВЫЕ ПОЛЯ
    wallpaper = models.ImageField(upload_to='wallpapers/', blank=True, null=True, verbose_name="Обои чата")
    last_seen = models.DateTimeField(default=timezone.now)
    
    # Активные украшения
    active_frame = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='users_with_frame')
    active_name_color = models.ForeignKey(ShopItem, on_delete=models.SET_NULL, null=True, blank=True, related_name='users_with_color')
    message_glow_color = models.CharField(max_length=20, blank=True, null=True)

    def __str__(self): return self.user.username
    
    # Проверка онлайна (был активен в последние 5 минут)
    def is_online(self):
        return self.last_seen >= timezone.now() - timezone.timedelta(minutes=5)

# --- ПОДАРКИ ---
class GiftItem(models.Model):
    RARITY_CHOICES = (('common', 'Обычный'), ('rare', 'Редкий'), ('legendary', 'Легендарный'))
    name = models.CharField(max_length=100)
    image = models.ImageField(upload_to='gifts/')
    price = models.PositiveIntegerField()
    rarity = models.CharField(max_length=20, choices=RARITY_CHOICES, default='common')
    glow_color = models.CharField(max_length=20, default="#ffffff")
    is_mystery_box = models.BooleanField(default=False)
    deadline = models.DateTimeField(null=True, blank=True)
    is_available = models.BooleanField(default=True)
    stock = models.PositiveIntegerField(null=True, blank=True)
    def __str__(self): return self.name

class UserGift(models.Model):
    item = models.ForeignKey(GiftItem, on_delete=models.CASCADE)
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_gifts')
    sender = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='sent_gifts')
    message = models.CharField(max_length=200, blank=True, null=True)
    is_pinned = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

# --- ЧАТЫ И СООБЩЕНИЯ ---
class Room(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    admin = models.ForeignKey(User, on_delete=models.CASCADE, related_name='admin_rooms')
    members = models.ManyToManyField(User, related_name='rooms')
    avatar = models.ImageField(upload_to='room_avatars/', blank=True, null=True)
    invite_token = models.UUIDField(default=uuid.uuid4)

class Message(models.Model):
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    receiver = models.ForeignKey(User, on_delete=models.CASCADE, related_name='received_messages', null=True, blank=True)
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='messages', null=True, blank=True)
    
    content = models.TextField(blank=True, null=True)
    image = models.ImageField(upload_to='chat_images/', blank=True, null=True)
    audio = models.FileField(upload_to='chat_audio/', blank=True, null=True)
    gift = models.ForeignKey(UserGift, on_delete=models.SET_NULL, null=True, blank=True, related_name='linked_message')
    
    # ПОЛЕ ДЛЯ ОТВЕТА (REPLY)
    reply_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='replies')
    
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    is_edited = models.BooleanField(default=False)
    
    class Meta: ordering = ['timestamp']

# --- РЕАКЦИИ ---
class MessageReaction(models.Model):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    emoji = models.CharField(max_length=10) # Например: 🔥, ❤️
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('message', 'user') # Один юзер - одна реакция на сообщение

# --- ВСПОМОГАТЕЛЬНЫЕ ---
class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.IntegerField()
    description = models.CharField(max_length=255)
    timestamp = models.DateTimeField(auto_now_add=True)

class Notification(models.Model):
    TYPE_CHOICES = (('system', 'Системное'), ('invite', 'Приглашение'), ('gift', 'Подарок'), ('transfer', 'Перевод'))
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='system')
    content = models.TextField()
    related_room = models.ForeignKey(Room, on_delete=models.CASCADE, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    class Meta: ordering = ['-created_at']

class GlobalAnnouncement(models.Model):
    title = models.CharField(max_length=100); content = models.TextField(); created_at = models.DateTimeField(auto_now_add=True); is_active = models.BooleanField(default=True)
class BroadcastNotification(models.Model):
    message = models.TextField(); created_at = models.DateTimeField(auto_now_add=True)

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created: Profile.objects.create(user=instance)
@receiver(post_save, sender=BroadcastNotification)
def send_broadcast_to_all(sender, instance, created, **kwargs):
    if created:
        users = User.objects.all()
        Notification.objects.bulk_create([Notification(user=u, type='system', content=instance.message) for u in users])