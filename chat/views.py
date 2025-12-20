from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q
from django.http import JsonResponse
from .models import (
    Message, GlobalAnnouncement, Room, Profile, Notification, 
    GiftItem, UserGift, Transaction, ShopItem, UserPurchase, MessageReaction
)
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.db import transaction
from django.utils import timezone
import datetime
import random
import uuid

# --- ВСПОМОГАТЕЛЬНЫЕ ---
def update_user_status(user):
    # Безопасное обновление статуса
    try:
        if hasattr(user, 'profile'):
            user.profile.last_seen = timezone.now()
            user.profile.save(update_fields=['last_seen'])
    except: pass

# --- ГЛАВНАЯ СТРАНИЦА ---
@login_required
def index(request):
    update_user_status(request.user)
    can_claim_bonus = False
    try:
        if hasattr(request.user, 'profile') and request.user.profile.last_bonus_date != timezone.now().date():
            can_claim_bonus = True
    except: pass
    
    notifications = request.user.notifications.all().order_by('-created_at')
    has_unread = notifications.filter(is_read=False).exists()
    announcement = GlobalAnnouncement.objects.filter(is_active=True).last()
    
    # Безопасная загрузка комнат (защита от ошибок БД)
    rooms_data = []
    try:
        for r in request.user.rooms.all()[:10]:
            rooms_data.append({'room': r})
    except: pass
        
    return render(request, 'chat/index.html', {'rooms_data': rooms_data, 'announcement': announcement, 'notifications': notifications, 'has_unread': has_unread, 'can_claim_bonus': can_claim_bonus})

# --- API СПИСКА ЧАТОВ (С ЗАЩИТОЙ ОТ ОШИБОК) ---
@login_required
def get_chat_list(request):
    update_user_status(request.user)
    users_data = []
    query = request.GET.get('q')
    
    # Загружаем пользователей
    base_user_query = User.objects.select_related('profile', 'profile__active_frame', 'profile__active_name_color', 'profile__role')

    if query:
        contacts = base_user_query.filter(
            Q(username__icontains=query) | Q(profile__display_name__icontains=query)
        ).exclude(id=request.user.id)[:20]
    else:
        # Находим собеседников по сообщениям
        my_messages = Message.objects.filter(Q(sender=request.user) | Q(receiver=request.user)).values_list('sender_id', 'receiver_id')
        contact_ids = set()
        for s, r in my_messages:
            contact_ids.add(s)
            contact_ids.add(r)
        if request.user.id in contact_ids: contact_ids.remove(request.user.id)
        
        contacts = base_user_query.filter(id__in=contact_ids)
    
    # Собираем данные с проверкой ошибок (Try/Except внутри цикла)
    for u in contacts:
        try:
            # Если профиля нет (битый юзер, удален некорректно), пропускаем его
            if not hasattr(u, 'profile'): continue

            last_msg = Message.objects.filter(
                (Q(sender=request.user, receiver=u) | Q(sender=u, receiver=request.user)) & Q(room__isnull=True)
            ).only('content', 'image', 'gift', 'audio', 'timestamp', 'sender').last()
            
            unread_count = Message.objects.filter(sender=u, receiver=request.user, is_read=False).count()
            timestamp_obj = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
            
            msg_text = "Начните общение"
            if last_msg:
                timestamp_obj = last_msg.timestamp
                prefix = "Вы: " if last_msg.sender_id == request.user.id else ""
                content = last_msg.content if last_msg.content else ("📷 Фото" if last_msg.image else ("🎁 Подарок" if last_msg.gift_id else "🎤 Голосовое"))
                msg_text = f"{prefix}{content}"
            elif query:
                msg_text = "Нажмите, чтобы написать"

            users_data.append({
                'id': u.id, 
                'username': u.username, 
                'display_name': u.profile.display_name or u.username,
                'avatar': u.profile.avatar.url if u.profile.avatar else None,
                'is_online': u.profile.is_online(), 
                'last_msg': msg_text,
                'timestamp_str': last_msg.timestamp.strftime("%H:%M") if last_msg else "",
                'sort_time': timestamp_obj, 
                'unread_count': unread_count,
                # ВАЖНО: передаем цвет свечения
                'glow_color': u.profile.message_glow_color, 
                'frame_url': u.profile.active_frame.image.url if u.profile.active_frame else None,
                'name_css': u.profile.active_name_color.css_value if u.profile.active_name_color else None
            })
        except Exception as e:
            continue # Если ошибка с одним юзером, просто идем к следующему

    users_data.sort(key=lambda x: x['sort_time'], reverse=True)
    for u in users_data: del u['sort_time']
    
    rooms_data = []
    if not query:
        for r in request.user.rooms.prefetch_related('messages').all():
            try:
                last_msg = r.messages.last()
                rooms_data.append({
                    'room': {'id': r.id, 'name': r.name, 'avatar': r.avatar.url if r.avatar else None}, 
                    'last_msg': {'content': last_msg.content if last_msg else None, 'timestamp': last_msg.timestamp if last_msg else None}
                })
            except: continue

    return JsonResponse({'users': users_data, 'rooms': rooms_data, 'has_unread_notifs': request.user.notifications.filter(is_read=False).exists()})

# --- ФОРМАТЕР СООБЩЕНИЙ (С GLOW) ---
def format_messages(request, messages):
    data = []
    for msg in messages:
        try:
            # Защита от удаленных отправителей
            if not msg.sender or not hasattr(msg.sender, 'profile'): continue

            sender_profile = msg.sender.profile
            av = sender_profile.avatar.url if sender_profile.avatar else None
            
            gift_data = None
            if msg.gift: 
                gift_data = {'id': msg.gift.id, 'name': msg.gift.item.name, 'image_url': msg.gift.item.image.url, 'glow_color': msg.gift.item.glow_color, 'message': msg.gift.message}
            
            reply_data = None
            if msg.reply_to: 
                reply_data = {'sender': msg.reply_to.sender.username, 'content': msg.reply_to.content if msg.reply_to.content else "Вложение"}
            
            reactions = {}
            for r in msg.reactions.all(): reactions[r.emoji] = reactions.get(r.emoji, 0) + 1

            data.append({
                "id": msg.id, 
                "sender": msg.sender.username, 
                "display_name": sender_profile.display_name or msg.sender.username,
                "avatar_url": av, 
                "frame_url": sender_profile.active_frame.image.url if sender_profile.active_frame else None,
                "name_css": sender_profile.active_name_color.css_value if sender_profile.active_name_color else None,
                # ВАЖНО: Возвращаем цвет свечения для сообщений
                "glow_color": sender_profile.message_glow_color, 
                "content": msg.content, 
                "image_url": msg.image.url if msg.image else None, 
                "audio_url": msg.audio.url if msg.audio else None,
                "is_me": msg.sender == request.user, 
                "timestamp": msg.timestamp.strftime("%H:%M"),
                "gift": gift_data, 
                "reply_to": reply_data, 
                "reactions": reactions, 
                "is_read": msg.is_read
            })
        except: continue
    return JsonResponse({"messages": data})

@login_required
def get_messages(request, user_id):
    u = get_object_or_404(User, id=user_id)
    Message.objects.filter(sender=u, receiver=request.user, is_read=False).update(is_read=True)
    
    msgs = Message.objects.filter(
        (Q(sender=request.user, receiver=u)|Q(sender=u, receiver=request.user))&Q(room__isnull=True)
    ).select_related(
        'sender__profile', 'sender__profile__active_frame', 'sender__profile__active_name_color', 'sender__profile__role',
        'gift__item', 'reply_to__sender'
    ).prefetch_related('reactions').order_by('timestamp')
    
    return format_messages(request, msgs)

@login_required
def get_group_messages(request, room_id):
    r = get_object_or_404(Room, id=room_id)
    if request.user not in r.members.all(): return JsonResponse({"messages": []})
    msgs = r.messages.select_related('sender__profile', 'sender__profile__role').prefetch_related('reactions').all()
    return format_messages(request, msgs)

# --- ОТПРАВКА СООБЩЕНИЙ ---
@login_required
def send_message(request, user_id):
    if request.method == 'POST':
        reply_msg = Message.objects.filter(id=request.POST.get('reply_to')).first() if request.POST.get('reply_to') else None
        Message.objects.create(sender=request.user, receiver=get_object_or_404(User, id=user_id), content=request.POST.get('content'), image=request.FILES.get('image'), audio=request.FILES.get('audio'), reply_to=reply_msg)
        return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'})

@login_required
def send_group_message(request, room_id):
    if request.method == 'POST':
        r = get_object_or_404(Room, id=room_id)
        if request.user in r.members.all():
            reply_msg = Message.objects.filter(id=request.POST.get('reply_to')).first() if request.POST.get('reply_to') else None
            Message.objects.create(sender=request.user, room=r, content=request.POST.get('content'), image=request.FILES.get('image'), audio=request.FILES.get('audio'), reply_to=reply_msg)
            return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'})

@login_required
def toggle_reaction(request, msg_id):
    if request.method == 'POST':
        msg = get_object_or_404(Message, id=msg_id)
        emoji = request.POST.get('emoji')
        existing = MessageReaction.objects.filter(message=msg, user=request.user)
        if existing.exists():
            if existing.first().emoji == emoji: existing.delete(); return JsonResponse({'status': 'removed'})
            else: existing.delete()
        MessageReaction.objects.create(message=msg, user=request.user, emoji=emoji)
        return JsonResponse({'status': 'added'})
    return JsonResponse({'status': 'error'})

@login_required
def delete_message(request, msg_id):
    m = get_object_or_404(Message, id=msg_id)
    if m.sender == request.user: m.delete(); return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'})

@login_required
def edit_message(request, msg_id):
    m = get_object_or_404(Message, id=msg_id)
    if m.sender == request.user and request.method == 'POST': 
        m.content = request.POST.get('content'); m.is_edited = True; m.save(); return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error'})

# --- ФИНАНСЫ И ПОДАРКИ ---
@login_required
@transaction.atomic
def transfer_coins(request):
    if request.method == 'POST':
        try: amount = int(request.POST.get('amount'))
        except: return JsonResponse({'status': 'error', 'message': 'Неверная сумма'})
        recipient = get_object_or_404(User, id=request.POST.get('recipient_id'))
        if amount <= 0: return JsonResponse({'status': 'error', 'message': 'Некорректная сумма'})
        if request.user.profile.balance < amount: return JsonResponse({'status': 'error', 'message': 'Недостаточно средств'})
        request.user.profile.balance -= amount; recipient.profile.balance += amount
        request.user.profile.save(); recipient.profile.save()
        Transaction.objects.create(user=request.user, amount=-amount, description=f"Перевод {recipient.username}")
        Transaction.objects.create(user=recipient, amount=amount, description=f"Перевод от {request.user.username}")
        Notification.objects.create(user=recipient, type='transfer', content=f"💰 Перевод {amount} 💎 от {request.user.username}")
        return JsonResponse({'status': 'ok', 'new_balance': request.user.profile.balance})
    return JsonResponse({'status': 'error'})

@login_required
@transaction.atomic
def transfer_gift(request):
    if request.method == 'POST':
        gift_id = request.POST.get('gift_id')
        target_username = request.POST.get('target_username')
        user_gift = get_object_or_404(UserGift, id=gift_id, owner=request.user)
        try: target_user = User.objects.get(username=target_username)
        except User.DoesNotExist: return JsonResponse({'status': 'error', 'message': 'Пользователь не найден'})
        if target_user == request.user: return JsonResponse({'status': 'error', 'message': 'Нельзя дарить себе'})
        if request.user.profile.balance < 30: return JsonResponse({'status': 'error', 'message': 'Нужно 30 💎 для передачи'})
        request.user.profile.balance -= 30; request.user.profile.save()
        user_gift.owner = target_user; user_gift.sender = request.user; user_gift.is_pinned = False; user_gift.is_hidden = False; user_gift.created_at = timezone.now(); user_gift.save()
        Notification.objects.create(user=target_user, type='gift', content=f"🎁 Вам передарили подарок: {user_gift.item.name} от {request.user.username}")
        Message.objects.create(sender=request.user, receiver=target_user, gift=user_gift)
        return JsonResponse({'status': 'ok', 'message': 'Подарок передан!'})
    return JsonResponse({'status': 'error'})

@login_required
def decoration_shop(request):
    return render(request, 'chat/decoration_shop.html', {'frames': ShopItem.objects.filter(item_type='frame'), 'colors': ShopItem.objects.filter(item_type='color')})

@login_required
def buy_decoration(request, item_id):
    item = get_object_or_404(ShopItem, id=item_id)
    if request.user.profile.balance >= item.price:
        if not UserPurchase.objects.filter(user=request.user, item=item).exists():
             request.user.profile.balance -= item.price; UserPurchase.objects.create(user=request.user, item=item)
        if item.item_type == 'frame': request.user.profile.active_frame = item
        if item.item_type == 'color': request.user.profile.active_name_color = item
        request.user.profile.save(); return JsonResponse({'status': 'ok'})
    return JsonResponse({'status': 'error', 'message': 'Мало денег'})

@login_required
def claim_daily_bonus(request):
    p = request.user.profile
    if p.last_bonus_date != timezone.now().date():
        p.balance += 3; p.last_bonus_date = timezone.now().date(); p.save()
        return JsonResponse({'status': 'ok', 'new_balance': p.balance})
    return JsonResponse({'status': 'error', 'message': 'Уже получено'})

@login_required
def profile_view(request, user_id):
    profile_user = get_object_or_404(User, id=user_id)
    all_gifts = profile_user.received_gifts.select_related('item').all().order_by('-created_at')
    if request.user != profile_user: all_gifts = all_gifts.filter(is_hidden=False)
    return render(request, 'chat/profile_view.html', {'profile_user': profile_user, 'pinned_gifts': all_gifts.filter(is_pinned=True)[:3], 'regular_gifts': all_gifts.filter(is_pinned=False)})

@login_required
def settings(request):
    if request.method == 'POST': 
        if request.POST.get('username'): request.user.username = request.POST.get('username'); request.user.save()
        p = request.user.profile; p.display_name = request.POST.get('display_name'); p.bio = request.POST.get('bio')
        if request.FILES.get('avatar'): p.avatar = request.FILES.get('avatar')
        if request.FILES.get('banner'): p.banner = request.FILES.get('banner')
        p.save(); return redirect('profile_view', user_id=request.user.id)
    return render(request, 'chat/settings.html')

@login_required
def upload_wallpaper(request):
    if request.method == 'POST' and request.FILES.get('wallpaper'):
        request.user.profile.wallpaper = request.FILES.get('wallpaper'); request.user.profile.save()
    return redirect('settings')

@login_required
def upload_banner(request):
    if request.method == 'POST' and request.FILES.get('banner'):
        request.user.profile.banner = request.FILES.get('banner'); request.user.profile.save()
    return redirect('profile_view', user_id=request.user.id)

@login_required
def gift_shop(request):
    gifts = GiftItem.objects.filter(is_available=True)
    recipient = get_object_or_404(User, id=request.GET.get('to_user')) if request.GET.get('to_user') else None
    return render(request, 'chat/gift_shop.html', {'gifts': gifts, 'recipient': recipient})

@login_required
def buy_gift(request, gift_id):
    if request.method == 'POST':
        item = get_object_or_404(GiftItem, id=gift_id)
        if request.user.profile.balance < item.price: return JsonResponse({'status': 'error', 'message': 'Мало денег'})
        request.user.profile.balance -= item.price; request.user.profile.save()
        recp = get_object_or_404(User, id=request.POST.get('recipient_id'))
        final_item = item
        if item.is_mystery_box:
            pool = GiftItem.objects.filter(is_available=True, is_mystery_box=False)
            if pool.exists(): final_item = random.choice(pool)
        UserGift.objects.create(item=final_item, owner=recp, sender=request.user, message=request.POST.get('message', ''))
        Notification.objects.create(user=recp, type='gift', content=f"🎁 Подарок от {request.user.username}")
        Message.objects.create(sender=request.user, receiver=recp, gift=UserGift.objects.last())
        return JsonResponse({'status': 'ok', 'real_item': final_item.name})
    return JsonResponse({'status': 'error'})

@login_required
def toggle_gift_visibility(request, gift_id):
    g=get_object_or_404(UserGift, id=gift_id); 
    if g.owner==request.user: g.is_hidden=not g.is_hidden; g.save(); return JsonResponse({'status':'ok', 'is_hidden': g.is_hidden})
    return JsonResponse({'status':'error'})

@login_required
def toggle_pin_gift(request, gift_id):
    g=get_object_or_404(UserGift, id=gift_id);
    if g.owner==request.user:
        if not g.is_pinned and UserGift.objects.filter(owner=request.user, is_pinned=True).count()>=3: return JsonResponse({'status':'error','message':'Максимум 3'})
        g.is_pinned=not g.is_pinned; g.save(); return JsonResponse({'status':'ok'})
    return JsonResponse({'status':'error'})

@login_required
def room(request, user_id):
    chat_user = get_object_or_404(User, id=user_id)
    Message.objects.filter(sender=chat_user, receiver=request.user, is_read=False).update(is_read=True)
    return render(request, 'chat/room.html', {'chat_user': chat_user})

@login_required
def group_room(request, room_id):
    room = get_object_or_404(Room, id=room_id)
    if request.user not in room.members.all(): return redirect('index')
    return render(request, 'chat/group_room.html', {'room': room})

@login_required
def create_group(request):
    if request.method=='POST': 
        r=Room.objects.create(name=request.POST.get('name'), admin=request.user, avatar=request.FILES.get('avatar')); r.members.add(request.user); return redirect('group_room', room_id=r.id)
    return render(request, 'chat/create_group.html', {'all_users': User.objects.exclude(id=request.user.id)})

@login_required
def join_by_code(request):
    if request.method=='POST':
        try: r=Room.objects.get(invite_token=request.POST.get('code')); r.members.add(request.user); return redirect('group_room', room_id=r.id)
        except: pass
    return redirect('index')

@login_required
def leave_group(request, room_id):
    r=get_object_or_404(Room, id=room_id); 
    if request.user in r.members.all(): r.members.remove(request.user); r.save()
    return redirect('index')

@login_required
def update_group_settings(request, room_id):
    r=get_object_or_404(Room, id=room_id)
    if request.user==r.admin and request.method=='POST':
        r.name=request.POST.get('name'); 
        if request.FILES.get('avatar'): r.avatar=request.FILES.get('avatar')
        r.save()
    return redirect('group_room', room_id=r.id)

@login_required
def reset_invite_code(request, room_id):
    r=get_object_or_404(Room, id=room_id)
    if request.user==r.admin: r.invite_token=uuid.uuid4(); r.save()
    return redirect('group_room', room_id=r.id)

@login_required
def mark_notifications_read(request): request.user.notifications.filter(is_read=False).update(is_read=True); return JsonResponse({'status':'ok'})
@login_required
def clear_notifications(request): request.user.notifications.all().delete(); return redirect('index')
@login_required
def accept_invite(request, notif_id): 
    n=get_object_or_404(Notification, id=notif_id, user=request.user); 
    if n.related_room: n.related_room.members.add(request.user); n.delete()
    return redirect('index')
@login_required
def decline_invite(request, notif_id): get_object_or_404(Notification, id=notif_id, user=request.user).delete(); return redirect('index')

@login_required
def toggle_verification(request, user_id):
    if request.user.is_superuser: u=get_object_or_404(User, id=user_id); u.profile.is_verified=not u.profile.is_verified; u.profile.save()
    return redirect('profile_view', user_id=user_id)

def register(request):
    if request.method=='POST':
        f=UserCreationForm(request.POST); 
        if f.is_valid(): login(request, f.save()); return redirect('index')
    return render(request, 'chat/register.html', {'form': UserCreationForm()})