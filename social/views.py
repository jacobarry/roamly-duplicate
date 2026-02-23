# social/views.py
from __future__ import annotations

import json
from typing import Optional

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, Max, Exists, OuterRef
from django.db.models.functions import Lower
from django.http import JsonResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from django.urls import reverse

from .models import (
    Activity,
    Notification,
    Like,
    Bookmark,
    Mute,
    Block,
    Report,
    MessageThread,
    ThreadParticipant,
    Message,
)
from .forms import ComposeMessageForm, ReplyMessageForm
from users.models import UserFollow, Profile  # social graph lives in users app

UserModel = settings.AUTH_USER_MODEL  # kept for reference if needed elsewhere


# ---------------------------------------------------------------------
# Helpers (generic)
# ---------------------------------------------------------------------

def _json_bad_request(msg: str) -> HttpResponseBadRequest:
    return HttpResponseBadRequest(msg)

def _parse_json(request):
    try:
        return json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return None

def _ct_and_obj(ct_label: str, object_id: int):
    """
    Resolve "app_label.model" + id => (ContentType, instance) or (None, None).
    """
    try:
        app_label, model = ct_label.split(".", 1)
    except ValueError:
        return None, None

    try:
        ct = ContentType.objects.get(app_label=app_label, model=model)
    except ContentType.DoesNotExist:
        return None, None

    model_cls = ct.model_class()
    try:
        obj = model_cls.objects.get(pk=object_id)
    except model_cls.DoesNotExist:
        return None, None

    return ct, obj

def _serialize_notification(n: Notification):
    return {
        "id": n.id,
        "verb": n.verb,
        "message": n.message,
        "is_read": n.is_read,
        "actor": getattr(n.actor, "id", None),
        "actor_name": getattr(n.actor, "email", None) or getattr(n.actor, "username", None),
        "target": {
            "content_type": f"{n.target_ct.app_label}.{n.target_ct.model}" if n.target_ct else None,
            "object_id": n.target_id,
        },
        "created_at": n.created_at.isoformat(),
    }

def _serialize_activity(a: Activity):
    return {
        "id": a.id,
        "actor": getattr(a.actor, "id", None),
        "actor_name": getattr(a.actor, "email", None) or getattr(a.actor, "username", None),
        "verb": a.verb,
        "target": {
            "content_type": f"{a.target_ct.app_label}.{a.target_ct.model}" if a.target_ct else None,
            "object_id": a.target_id,
            "repr": str(a.target) if a.target else None,
        },
        "privacy": a.privacy,
        "created_at": a.created_at.isoformat(),
    }

def _create_activity(actor, verb: str, target_obj=None, subject_obj=None, privacy: str = "public"):
    kwargs = {"actor": actor, "verb": verb, "privacy": privacy}
    if target_obj is not None:
        kwargs["target_ct"] = ContentType.objects.get_for_model(target_obj.__class__)
        kwargs["target_id"] = target_obj.pk
    if subject_obj is not None:
        kwargs["subject_ct"] = ContentType.objects.get_for_model(subject_obj.__class__)
        kwargs["subject_id"] = subject_obj.pk
    return Activity.objects.create(**kwargs)

def _notify(user, *, actor=None, verb: str, message: str = "", target_obj=None):
    kwargs = {"user": user, "actor": actor, "verb": verb, "message": message}
    if target_obj is not None:
        kwargs["target_ct"] = ContentType.objects.get_for_model(target_obj.__class__)
        kwargs["target_id"] = target_obj.pk
    return Notification.objects.create(**kwargs)

def _get_user_profile_by_id_or_slug(data) -> Optional[Profile]:
    """
    Accepts {"user_id": 123} or {"slug": "jacob"} and returns that user's Profile.
    Raises 404 if id/slug provided but not found. Returns None if neither provided.
    """
    user_id = data.get("user_id")
    slug = data.get("slug")
    if user_id:
        return get_object_or_404(Profile, user_id=user_id)
    if slug:
        return get_object_or_404(Profile, public_slug=slug)
    return None

def _profile_by_slug(slug: str) -> Profile:
    return get_object_or_404(Profile, public_slug=slug)

def _notify_follow(follower_user, followee_user):
    """
    Fire a lightweight notification when someone is followed.
    Never block the follow flow on notification errors.
    """
    try:
        if follower_user == followee_user:
            return
        Notification.objects.create(
            user=followee_user,
            actor=follower_user,
            verb="followed",
            message=f"{getattr(follower_user, 'email', 'Someone')} started following you.",
        )
    except Exception:
        pass


# ---------------------------------------------------------------------
# Messaging permission helpers (crew-only / no-one)
# ---------------------------------------------------------------------

def _is_travel_crew(a, b) -> bool:
    """
    Are 'a' and 'b' connected by follow in either direction?
    """
    if not a or not b or a == b:
        return False
    return (
        UserFollow.objects.filter(follower=a, followee=b).exists() or
        UserFollow.objects.filter(follower=b, followee=a).exists()
    )

def _can_message(sender, recipient) -> bool:
    """
    Enforce recipient's preference via Profile.allows_message_from(sender).
    Falls back to crew check if profile missing (defensive).
    """
    try:
        rprof = recipient.profile
    except Profile.DoesNotExist:
        return _is_travel_crew(sender, recipient)
    return rprof.allows_message_from(sender)


# ---------------------------------------------------------------------
# Notifications (JSON)
# ---------------------------------------------------------------------

@login_required
@require_GET
def notifications_list(request):
    """
    GET /social/notifications/?unread=1&limit=20&offset=0
    """
    unread_only = request.GET.get("unread") in ("1", "true", "True")
    limit = int(request.GET.get("limit", 20))
    offset = int(request.GET.get("offset", 0))

    qs = Notification.objects.filter(user=request.user).order_by("-created_at")
    if unread_only:
        qs = qs.filter(is_read=False)

    items = [_serialize_notification(n) for n in qs[offset : offset + limit]]
    return JsonResponse({"results": items, "count": qs.count()}, status=200)

@login_required
@require_GET
def notifications_count(request):
    unread = Notification.objects.filter(user=request.user, is_read=False).count()
    return JsonResponse({"unread": unread}, status=200)

@login_required
@require_POST
@csrf_protect
def notifications_mark_read(request):
    """
    POST {"ids":[1,2,3]} or {"all": true}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    if data.get("all"):
        Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
        return JsonResponse({"ok": True, "marked": "all"}, status=200)

    ids = data.get("ids", [])
    if not isinstance(ids, list):
        return _json_bad_request("'ids' must be a list")
    updated = Notification.objects.filter(user=request.user, id__in=ids).update(is_read=True)
    return JsonResponse({"ok": True, "updated": updated}, status=200)


# ---------------------------------------------------------------------
# Activity Feed (JSON)
# ---------------------------------------------------------------------

@login_required
@require_GET
def activity_feed(request):
    """
    GET /social/feed/?scope=following|me|global&limit=20&offset=0
    """
    scope = (request.GET.get("scope") or "following").lower()
    limit = int(request.GET.get("limit", 20))
    offset = int(request.GET.get("offset", 0))

    base = Activity.objects.all().select_related("actor")

    # Exclude actors the viewer has muted/blocked
    muted_ids = list(Mute.objects.filter(user=request.user).values_list("muted_user_id", flat=True))
    blocked_ids = list(Block.objects.filter(user=request.user).values_list("blocked_user_id", flat=True))
    base = base.exclude(actor_id__in=set(muted_ids + blocked_ids))

    if scope == "me":
        qs = base.filter(actor=request.user)
    elif scope == "global":
        qs = base.filter(privacy="public")
    else:
        # following
        followee_ids = UserFollow.objects.filter(follower=request.user).values_list("followee_id", flat=True)
        qs = base.filter(Q(actor_id__in=followee_ids) | Q(actor=request.user))

    qs = qs.order_by("-created_at")
    items = [_serialize_activity(a) for a in qs[offset : offset + limit]]
    return JsonResponse({"results": items, "count": qs.count()}, status=200)


# ---------------------------------------------------------------------
# Follows (JSON)
# ---------------------------------------------------------------------

@login_required
@require_POST
@csrf_protect
def follow_user_api(request):
    """
    POST {"user_id":123} or {"slug":"public-slug"}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")
    if profile.user_id == request.user.id:
        return _json_bad_request("Cannot follow yourself")

    obj, created = UserFollow.objects.get_or_create(follower=request.user, followee=profile.user)
    if created:
        _create_activity(actor=request.user, verb="followed", target_obj=profile.user, privacy="public")
        _notify(
            profile.user,
            actor=request.user,
            verb="followed",
            message=f"{getattr(request.user,'email', 'Someone')} followed you.",
            target_obj=profile.user,
        )
    return JsonResponse({"ok": True, "following": True}, status=200)

@login_required
@require_POST
@csrf_protect
def unfollow_user_api(request):
    """
    POST {"user_id":123} or {"slug":"public-slug"}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")
    if profile.user_id == request.user.id:
        return _json_bad_request("Cannot unfollow yourself")

    deleted, _ = UserFollow.objects.filter(follower=request.user, followee=profile.user).delete()
    return JsonResponse({"ok": True, "following": False, "deleted": deleted}, status=200)


# ---------------------------------------------------------------------
# Likes & Bookmarks (Generic, JSON)
# ---------------------------------------------------------------------

@login_required
@require_POST
@csrf_protect
def like_api(request):
    """
    POST {"content_type":"app_label.model", "object_id": 123}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    ct_label = data.get("content_type")
    object_id = data.get("object_id")
    if not ct_label or not object_id:
        return _json_bad_request("content_type and object_id are required")

    ct, obj = _ct_and_obj(ct_label, object_id)
    if obj is None:
        return _json_bad_request("Target not found")

    Like.objects.get_or_create(user=request.user, content_type=ct, object_id=obj.pk)
    _create_activity(actor=request.user, verb="liked", target_obj=obj, privacy="public")

    # Notify owner if present and not self
    owner_id = getattr(obj, "user_id", None)
    if owner_id and owner_id != request.user.id:
        _notify(obj.user, actor=request.user, verb="liked", message="Someone liked your item.", target_obj=obj)

    return JsonResponse({"ok": True, "liked": True}, status=200)

@login_required
@require_POST
@csrf_protect
def unlike_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    ct_label = data.get("content_type")
    object_id = data.get("object_id")
    if not ct_label or not object_id:
        return _json_bad_request("content_type and object_id are required")

    ct, obj = _ct_and_obj(ct_label, object_id)
    if obj is None:
        return _json_bad_request("Target not found")

    deleted, _ = Like.objects.filter(user=request.user, content_type=ct, object_id=obj.pk).delete()
    return JsonResponse({"ok": True, "liked": False, "deleted": deleted}, status=200)

@login_required
@require_POST
@csrf_protect
def bookmark_api(request):
    """
    POST {"content_type":"app_label.model", "object_id": 123}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    ct_label = data.get("content_type")
    object_id = data.get("object_id")
    if not ct_label or not object_id:
        return _json_bad_request("content_type and object_id are required")

    ct, obj = _ct_and_obj(ct_label, object_id)
    if obj is None:
        return _json_bad_request("Target not found")

    Bookmark.objects.get_or_create(user=request.user, content_type=ct, object_id=obj.pk)
    _create_activity(actor=request.user, verb="bookmarked", target_obj=obj, privacy="private")
    return JsonResponse({"ok": True, "bookmarked": True}, status=200)

@login_required
@require_POST
@csrf_protect
def unbookmark_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    ct_label = data.get("content_type")
    object_id = data.get("object_id")
    if not ct_label or not object_id:
        return _json_bad_request("content_type and object_id are required")

    ct, obj = _ct_and_obj(ct_label, object_id)
    if obj is None:
        return _json_bad_request("Target not found")

    deleted, _ = Bookmark.objects.filter(user=request.user, content_type=ct, object_id=obj.pk).delete()
    return JsonResponse({"ok": True, "bookmarked": False, "deleted": deleted}, status=200)


# ---------------------------------------------------------------------
# Mute / Block users (JSON)
# ---------------------------------------------------------------------

@login_required
@require_POST
@csrf_protect
def mute_user_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")
    if profile.user_id == request.user.id:
        return _json_bad_request("Cannot mute yourself")

    Mute.objects.get_or_create(user=request.user, muted_user=profile.user)
    return JsonResponse({"ok": True, "muted": True}, status=200)

@login_required
@require_POST
@csrf_protect
def unmute_user_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")

    deleted, _ = Mute.objects.filter(user=request.user, muted_user=profile.user).delete()
    return JsonResponse({"ok": True, "muted": False, "deleted": deleted}, status=200)

@login_required
@require_POST
@csrf_protect
def block_user_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")
    if profile.user_id == request.user.id:
        return _json_bad_request("Cannot block yourself")

    Block.objects.get_or_create(user=request.user, blocked_user=profile.user)
    # Optional: auto-unfollow relationships when blocking
    UserFollow.objects.filter(follower=request.user, followee=profile.user).delete()
    UserFollow.objects.filter(follower=profile.user, followee=request.user).delete()
    return JsonResponse({"ok": True, "blocked": True}, status=200)

@login_required
@require_POST
@csrf_protect
def unblock_user_api(request):
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    profile = _get_user_profile_by_id_or_slug(data)
    if profile is None:
        return _json_bad_request("Provide 'user_id' or 'slug'")

    deleted, _ = Block.objects.filter(user=request.user, blocked_user=profile.user).delete()
    return JsonResponse({"ok": True, "blocked": False, "deleted": deleted}, status=200)


# ---------------------------------------------------------------------
# Reports (JSON)
# ---------------------------------------------------------------------

@login_required
@require_POST
@csrf_protect
def report_content_api(request):
    """
    POST {"content_type":"app.model","object_id":123,"reason":"spam","notes":"..."}
    """
    data = _parse_json(request)
    if data is None:
        return _json_bad_request("Invalid JSON")

    ct_label = data.get("content_type")
    object_id = data.get("object_id")
    reason = (data.get("reason") or "").strip()
    notes = (data.get("notes") or "").strip()

    if not ct_label or not object_id or not reason:
        return _json_bad_request("content_type, object_id, and reason are required")

    ct, obj = _ct_and_obj(ct_label, object_id)
    if obj is None:
        return _json_bad_request("Target not found")

    rep = Report.objects.create(
        reporter=request.user,
        content_type=ct,
        object_id=obj.pk,
        reason=reason[:64],
        notes=notes[:2000],
        status="open",
    )
    return JsonResponse({"ok": True, "report_id": rep.id}, status=201)


# ---------------------------------------------------------------------
# HTML follow/unfollow (slug-based; easy to post from templates)
# ---------------------------------------------------------------------

@login_required
@require_POST
@csrf_protect
def follow_by_slug(request, slug):
    profile = _profile_by_slug(slug)
    if profile.user == request.user:
        messages.error(request, "You can’t follow yourself.")
        return redirect("users:public_profile", slug=slug)

    rel, created = UserFollow.objects.get_or_create(follower=request.user, followee=profile.user)
    if created:
        _notify_follow(request.user, profile.user)
        messages.success(request, f"You’re now following {profile.display_name or profile.user.email}.")
    else:
        messages.info(request, f"You already follow {profile.display_name or profile.user.email}.")
    return redirect("users:public_profile", slug=slug)

@login_required
@require_POST
@csrf_protect
def unfollow_by_slug(request, slug):
    profile = _profile_by_slug(slug)
    if profile.user == request.user:
        messages.error(request, "You can’t unfollow yourself.")
        return redirect("users:public_profile", slug=slug)

    deleted, _ = UserFollow.objects.filter(follower=request.user, followee=profile.user).delete()
    if deleted:
        messages.success(request, f"You’ve unfollowed {profile.display_name or profile.user.email}.")
    else:
        messages.info(request, f"You weren’t following {profile.display_name or profile.user.email}.")
    return redirect("users:public_profile", slug=slug)


# ---------------------------------------------------------------------
# Followers / Following Lists (simple HTML views)
# ---------------------------------------------------------------------

@login_required
def followers_list(request, slug):
    profile = _profile_by_slug(slug)
    rows = (
        UserFollow.objects
        .select_related("follower", "follower__profile")
        .filter(followee=profile.user)
        .order_by("-id")
    )
    return render(request, "social/followers_list.html", {
        "profile": profile,
        "rows": rows,
        "tab": "followers",
    })

@login_required
def following_list(request, slug):
    profile = _profile_by_slug(slug)
    rows = (
        UserFollow.objects
        .select_related("followee", "followee__profile")
        .filter(follower=profile.user)
        .order_by("-id")
    )
    return render(request, "social/following_list.html", {
        "profile": profile,
        "rows": rows,
        "tab": "following",
    })


# ---------------------------------------------------------------------
# Mailbox helpers (counts + renderer)
# ---------------------------------------------------------------------

def _ensure_participant(thread: MessageThread, user):
    tp, _ = ThreadParticipant.objects.get_or_create(thread=thread, user=user)
    return tp

def _other_participants(thread: MessageThread, me):
    return thread.threadparticipant_set.exclude(user=me).select_related("user__profile")

def _mail_counts(user):
    """Counts for sidebar badges."""
    inbox_unread = ThreadParticipant.objects.filter(user=user, is_deleted=False, unread_count__gt=0).count()
    inbox_total  = ThreadParticipant.objects.filter(user=user, is_deleted=False).count()

    # Sent = threads where I authored any message (and not deleted for me)
    sent_threads = ThreadParticipant.objects.filter(user=user, is_deleted=False).annotate(
        i_sent=Exists(Message.objects.filter(author=user, thread_id=OuterRef("thread_id")))
    ).filter(i_sent=True).count()

    trash_total = ThreadParticipant.objects.filter(user=user, is_deleted=True).count()
    return {
        "inbox_unread": inbox_unread,
        "inbox_total": inbox_total,
        "sent_total": sent_threads,
        "trash_total": trash_total,
    }

def _render_mailbox(request, template_name, context=None, active="inbox"):
    ctx = context or {}
    ctx["mail_counts"] = _mail_counts(request.user)
    ctx["mail_active"] = active  # 'inbox' | 'sent' | 'trash' | 'compose' | 'thread'
    return render(request, template_name, ctx)


# ---------------------------------------------------------------------
# Messaging (email-style) + guards
# ---------------------------------------------------------------------

@login_required
def messages_inbox(request):
    """
    Shows active threads for the user (unarchived, not deleted).
    """
    tps = (
        ThreadParticipant.objects
        .filter(user=request.user, is_deleted=False, is_archived=False)
        .select_related("thread")
        .annotate(last_ts=Max("thread__last_message_at"))
        .order_by("-last_ts", "-thread__id")
    )
    return _render_mailbox(request, "social/messages_inbox.html", {"rows": tps}, active="inbox")

@login_required
def messages_sent(request):
    """
    Threads where the current user has sent at least one message (not deleted).
    """
    user_msg_threads = Message.objects.filter(author=request.user, thread_id=OuterRef("thread_id"))
    tps = (
        ThreadParticipant.objects
        .filter(user=request.user, is_deleted=False)
        .annotate(i_sent=Exists(user_msg_threads))
        .filter(i_sent=True)
        .select_related("thread")
        .annotate(last_ts=Max("thread__last_message_at"))
        .order_by("-last_ts", "-thread__id")
    )
    return _render_mailbox(request, "social/messages_sent.html", {"rows": tps}, active="sent")

@login_required
def messages_trash(request):
    """
    Threads the current user has placed in trash (is_deleted=True).
    """
    tps = (
        ThreadParticipant.objects
        .filter(user=request.user, is_deleted=True)
        .select_related("thread")
        .annotate(last_ts=Max("thread__last_message_at"))
        .order_by("-last_ts", "-thread__id")
    )
    return _render_mailbox(request, "social/messages_trash.html", {"rows": tps}, active="trash")

@login_required
@require_http_methods(["GET", "POST"])
def messages_compose(request):
    """
    Start a brand-new thread with a single recipient.
    Respects recipient messaging preference via Profile.messaging_policy.
    """
    if request.method == "POST":
        form = ComposeMessageForm(request.POST)
        if form.is_valid():
            to_user = form.cleaned_data["to"]
            subject = (form.cleaned_data.get("subject") or "").strip()
            body = form.cleaned_data["body"]

            # GUARD: cannot message yourself
            if to_user == request.user:
                messages.error(request, "You can’t message yourself.")
                return _render_mailbox(request, "social/messages_compose.html", {"form": form}, active="compose")

            # GUARD: recipient must allow messages from me
            if not _can_message(request.user, to_user):
                messages.error(request, "You can’t message this user based on their preferences or connection.")
                return _render_mailbox(request, "social/messages_compose.html", {"form": form}, active="compose")

            # create thread
            thread = MessageThread.objects.create(
                subject=subject,
                last_message_at=timezone.now(),
            )
            # participants
            ThreadParticipant.objects.create(thread=thread, user=request.user, unread_count=0)
            ThreadParticipant.objects.create(thread=thread, user=to_user, unread_count=1)

            # first message
            Message.objects.create(thread=thread, author=request.user, body=body)

            # notify recipient (best-effort)
            try:
                Notification.objects.create(
                    user=to_user,
                    actor=request.user,
                    verb="messaged",
                    message=f"New message: “{subject or 'No subject'}”.",
                    target=None,
                )
            except Exception:
                pass

            messages.success(request, "Message sent.")
            return redirect("social:messages_thread", thread_id=thread.id)
    else:
        # prefills: ?to=email-or-slug&subject=...
        initial = {}
        to_raw = request.GET.get("to")
        if to_raw:
            initial["to"] = to_raw
        subject = request.GET.get("subject")
        if subject:
            initial["subject"] = subject
        form = ComposeMessageForm(initial=initial)

    return _render_mailbox(request, "social/messages_compose.html", {"form": form}, active="compose")

@login_required
@require_http_methods(["GET", "POST"])
def messages_thread(request, thread_id: int):
    """
    Thread view with message list and reply box.
    """
    thread = get_object_or_404(MessageThread, pk=thread_id)
    # Require participant or staff
    if not request.user.is_staff and not ThreadParticipant.objects.filter(
        thread=thread, user=request.user, is_deleted=False
    ).exists():
        return redirect("social:messages_inbox")

    tp_me = _ensure_participant(thread, request.user)

    if request.method == "POST":
        form = ReplyMessageForm(request.POST)
        if form.is_valid():
            body = form.cleaned_data["body"]

            # GUARD: for each other participant, ensure they accept messages from me
            for other in _other_participants(thread, request.user):
                if not _can_message(request.user, other.user):
                    messages.error(
                        request,
                        "Your message can’t be delivered due to the recipient’s messaging preferences."
                    )
                    return redirect("social:messages_thread", thread_id=thread.id)

            Message.objects.create(thread=thread, author=request.user, body=body)
            # bump thread time
            thread.last_message_at = timezone.now()
            thread.save(update_fields=["last_message_at"])
            # mark me read/unarchive
            tp_me.unread_count = 0
            tp_me.last_read_at = timezone.now()
            tp_me.is_archived = False
            tp_me.save(update_fields=["unread_count", "last_read_at", "is_archived"])
            # increment others' unread + notify
            for other in _other_participants(thread, request.user):
                other.unread_count = (other.unread_count or 0) + 1
                other.save(update_fields=["unread_count"])
                try:
                    Notification.objects.create(
                        user=other.user,
                        actor=request.user,
                        verb="messaged",
                        message=f"New message in “{thread.subject or 'Conversation'}”.",
                        target=None,
                    )
                except Exception:
                    pass
            return redirect("social:messages_thread", thread_id=thread.id)
    else:
        form = ReplyMessageForm()

    # mark messages read for me
    if tp_me.unread_count:
        tp_me.unread_count = 0
        tp_me.last_read_at = timezone.now()
        tp_me.save(update_fields=["unread_count", "last_read_at"])

    msgs = (
        Message.objects.filter(thread=thread)
        .select_related("author__profile")
        .order_by("created_at", "id")
    )

    others = list(_other_participants(thread, request.user))
    other = others[0] if others else None

    ctx = {
        "thread": thread,
        "messages": msgs,
        "form": form,
        "other": other,
    }
    return _render_mailbox(request, "social/messages_thread.html", ctx, active="thread")

@login_required
@require_POST
@csrf_protect
def messages_thread_archive_toggle(request, thread_id: int):
    tp = get_object_or_404(ThreadParticipant, thread_id=thread_id, user=request.user, is_deleted=False)
    tp.is_archived = not tp.is_archived
    tp.save(update_fields=["is_archived"])
    return redirect("social:messages_inbox")

@login_required
@require_POST
@csrf_protect
def messages_thread_trash(request, thread_id: int):
    """
    Move THIS user's copy to Trash (soft-delete).
    """
    tp = get_object_or_404(ThreadParticipant, thread_id=thread_id, user=request.user, is_deleted=False)
    tp.is_archived = False
    tp.is_deleted = True
    tp.save(update_fields=["is_archived", "is_deleted"])
    messages.success(request, "Moved to Trash.")
    return redirect("social:messages_trash")

@login_required
@require_POST
@csrf_protect
def messages_thread_restore(request, thread_id: int):
    """
    Restore THIS user's copy from Trash.
    """
    tp = get_object_or_404(ThreadParticipant, thread_id=thread_id, user=request.user, is_deleted=True)
    tp.is_deleted = False
    tp.save(update_fields=["is_deleted"])
    messages.success(request, "Restored from Trash.")
    return redirect("social:messages_inbox")

@login_required
@require_POST
@csrf_protect
def messages_thread_delete_hard(request, thread_id: int):
    """
    Permanently remove THIS user's participant row.
    If a thread ends up with zero participants, delete the thread + messages.
    """
    tp = get_object_or_404(ThreadParticipant, thread_id=thread_id, user=request.user)
    thread = tp.thread
    tp.delete()

    # If no one else participates, clean up the thread
    if not ThreadParticipant.objects.filter(thread=thread).exists():
        Message.objects.filter(thread=thread).delete()
        thread.delete()

    messages.success(request, "Conversation deleted.")
    return redirect("social:messages_trash")


# ---------------------------------------------------------------------
# Address book + Crew typeahead (only show people I’m allowed to message)
# ---------------------------------------------------------------------

@login_required
def messages_address_book(request):
    """
    Show followers + following (union, unique) as an address book,
    filtered by the recipient’s messaging preference relative to me.
    """
    me = request.user
    following_ids = UserFollow.objects.filter(follower=me).values_list("followee_id", flat=True)
    followers_ids = UserFollow.objects.filter(followee=me).values_list("follower_id", flat=True)
    user_ids = set(list(following_ids) + list(followers_ids))

    profiles_qs = Profile.objects.select_related("user").filter(user_id__in=user_ids).order_by(Lower("display_name"))
    # Only include profiles that allow messages from me
    profiles = [p for p in profiles_qs if p.allows_message_from(me)]

    return render(request, "social/messages_address_book.html", {"profiles": profiles})

@login_required
def crew_search_api(request):
    """
    Lightweight typeahead over Travel Crew (followers ∪ following).
    q: search term against display_name, first/last, slug, email
    Only returns people I’m allowed to message.
    """
    q = (request.GET.get("q") or "").strip()
    me = request.user

    following_ids = UserFollow.objects.filter(follower=me).values_list("followee_id", flat=True)
    followers_ids = UserFollow.objects.filter(followee=me).values_list("follower_id", flat=True)
    user_ids = set(list(following_ids) + list(followers_ids))

    qs = Profile.objects.select_related("user").filter(user_id__in=user_ids)

    if q:
        qs = qs.filter(
            Q(display_name__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(public_slug__icontains=q) |
            Q(user__email__icontains=q)
        )

    qs = qs.order_by(Lower("display_name"))[:50]

    # Only include allowed recipients
    allowed = [p for p in qs if p.allows_message_from(me)][:20]

    def row(p):
        label = (
            p.display_name
            or (" ".join(x for x in [p.first_name or "", p.last_name or ""]).strip())
            or p.user.email
        )
        return {
            "id": p.user_id,
            "slug": p.public_slug,
            "label": label,
            "email": p.user.email,
            "avatar": p.profile_picture.url if p.profile_picture else None,
        }

    return JsonResponse({"results": [row(p) for p in allowed]}, status=200)


# ---------------------------------------------------------------------
# Compose-to-slug helper (for public profile "Message" button)
# ---------------------------------------------------------------------

@login_required
def compose_to_slug(request, slug):
    prof = get_object_or_404(Profile, public_slug=slug)

    # Respect recipient preferences; if blocked, bounce back with a message
    if not prof.allows_message_from(request.user):
        messages.error(request, "This user isn’t accepting messages from you.")
        return redirect("users:public_profile", slug=slug)

    # Prefill ?to=<slug> which ComposeMessageForm accepts
    url = reverse("social:messages_compose") + f"?to={prof.public_slug}"
    return redirect(url)

# --- Follow status/toggle (slug-based, for AJAX buttons) ----------------------

@login_required
@require_http_methods(["GET"])
def follow_status_api(request, slug):
    profile = _profile_by_slug(slug)

    following = UserFollow.objects.filter(follower=request.user, followee=profile.user).exists()
    followers_count = UserFollow.objects.filter(followee=profile.user).count()
    following_count = UserFollow.objects.filter(follower=profile.user).count()

    return JsonResponse({
        "following": following,
        "counts": {"followers": followers_count, "following": following_count},
    }, status=200)


@login_required
@require_POST
@csrf_protect
def follow_toggle_api(request, slug):
    profile = _profile_by_slug(slug)
    if profile.user == request.user:
        return JsonResponse({"error": "cannot_follow_self"}, status=400)

    # Optional explicit action via ?action=follow|unfollow; otherwise toggle
    action = request.GET.get("action")
    exists = UserFollow.objects.filter(follower=request.user, followee=profile.user).exists()

    if action == "follow" or (action is None and not exists):
        UserFollow.objects.get_or_create(follower=request.user, followee=profile.user)
        _notify_follow(request.user, profile.user)
        following = True
    else:
        UserFollow.objects.filter(follower=request.user, followee=profile.user).delete()
        following = False

    followers_count = UserFollow.objects.filter(followee=profile.user).count()
    following_count = UserFollow.objects.filter(follower=profile.user).count()

    return JsonResponse({
        "ok": True,
        "following": following,
        "counts": {"followers": followers_count, "following": following_count},
    }, status=200)