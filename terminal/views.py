# terminal/views.py
from __future__ import annotations

import json
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import (
    Case,
    Count,
    Exists,
    IntegerField,
    OuterRef,
    Q,
    Value,
    When,
)
from django.http import HttpResponseForbidden, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from places.models import Place
from .forms import CommentForm, FeedItemForm
from .models import Comment, FeedItem, Follow, PostMedia, Reaction, Save


def feed(request):
    tab = request.GET.get("tab") or ("following" if request.user.is_authenticated else "discover")
    sort = request.GET.get("sort") or "latest"

    base = (
        FeedItem.objects
        .select_related("user", "review", "trip", "place")
        .prefetch_related("media")
    )

    # -----------------------------
    # Tab filtering
    # -----------------------------
    if tab == "following" and request.user.is_authenticated:
        following_ids = Follow.objects.filter(follower=request.user).values("following_id")
        qs = base.filter(Q(user=request.user) | Q(user_id__in=following_ids))
        if not qs.exists():
            qs = base
    elif tab == "tips":
        qs = base.filter(type="tip")
    elif tab == "trips":
        qs = base.filter(type="trip")
    else:
        qs = base

    # -----------------------------
    # Annotations for UI state
    # -----------------------------
    if request.user.is_authenticated:
        qs = qs.annotate(
            has_cheered=Exists(
                Reaction.objects.filter(
                    user=request.user,
                    feed_item=OuterRef("pk"),
                    kind=Reaction.Kind.CHEER,
                )
            ),
            has_packed=Exists(
                Save.objects.filter(user=request.user, feed_item=OuterRef("pk"))
            ),
            comments_count=Count("comments", distinct=True),
        )
    else:
        qs = qs.annotate(comments_count=Count("comments", distinct=True))

    # -----------------------------
    # Sorting
    # -----------------------------
    if sort == "top":
        qs = qs.annotate(
            cheers=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            )
        ).order_by("-cheers", "-created_at")
    else:
        qs = qs.order_by("-created_at")

    posts = list(qs[:100])

    # -----------------------------
    # Prefill composer place (from ?place=<slug>)
    # -----------------------------
    prefill_place = None
    place_slug = (request.GET.get("place") or "").strip()
    if place_slug:
        prefill_place = Place.objects.filter(slug=place_slug).first()

    # ============================================================
    # RIGHT COLUMN
    # ============================================================
    now = timezone.now()

    trending_posts = (
        FeedItem.objects.filter(created_at__gte=now - timedelta(days=7))
        .select_related("user", "place")
        .prefetch_related("media")
        .annotate(
            cheers=Count(
                "reactions",
                filter=Q(reactions__kind=Reaction.Kind.CHEER),
                distinct=True,
            ),
        )
        .order_by("-cheers", "-created_at")[:5]
    )

    trending_places = (
        Place.objects.filter(feed_items__created_at__gte=now - timedelta(days=14))
        .annotate(posts=Count("feed_items", distinct=True))
        .order_by("-posts")[:6]
    )

    suggested_users = []
    if request.user.is_authenticated:
        following_ids = Follow.objects.filter(follower=request.user).values_list("following_id", flat=True)

        me_profile = getattr(request.user, "profile", None)
        my_hometown = (getattr(me_profile, "hometown", "") or "").strip()
        my_types = list(getattr(me_profile, "travel_types", []) or [])
        my_primary_type = my_types[0] if my_types else None

        User = get_user_model()

        qs_users = (
            User.objects.select_related("profile")
            .exclude(id__in=following_ids)
            .exclude(id=request.user.id)
            .exclude(profile__public_slug__isnull=True)
            .annotate(
                followers_count=Count("terminal_follower_relations", distinct=True),
                same_hometown=(
                    Case(
                        When(profile__hometown__iexact=my_hometown, then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                    if my_hometown
                    else Value(0, output_field=IntegerField())
                ),
                shared_type=(
                    Case(
                        When(profile__travel_types__contains=[my_primary_type], then=Value(1)),
                        default=Value(0),
                        output_field=IntegerField(),
                    )
                    if my_primary_type
                    else Value(0, output_field=IntegerField())
                ),
                has_avatar=Case(
                    When(profile__profile_picture__isnull=False, then=Value(1)),
                    default=Value(0),
                    output_field=IntegerField(),
                ),
            )
            .order_by("-same_hometown", "-shared_type", "-has_avatar", "-followers_count")[:6]
        )

        suggested_users = list(qs_users)

    return render(
        request,
        "terminal/feed.html",
        {
            "active_tab": tab,
            "active_sort": sort,
            "posts": posts,
            "post_form": FeedItemForm(user=request.user if request.user.is_authenticated else None),
            "comment_form": CommentForm(),

            # Prefill support (for the inline composer on feed)
            "prefill_place": prefill_place,

            # Right column
            "trending_posts": trending_posts,
            "trending_places": trending_places,
            "suggested_users": suggested_users,
        },
    )


@login_required
def compose(request):
    """
    Compose page. Supports prefill via:
      /terminal/compose/?place=<place-slug>
    """
    prefill_place = None
    place_slug = (request.GET.get("place") or "").strip()
    if place_slug:
        prefill_place = Place.objects.filter(slug=place_slug).first()

    if request.method == "POST":
        form = FeedItemForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            item: FeedItem = form.save(commit=False)
            item.user = request.user

            # Safety net: if form didn't submit a place, apply prefill (rare but safe)
            if not getattr(item, "place_id", None) and prefill_place:
                item.place = prefill_place

            item.save()

            photos = request.FILES.getlist("photos") or []
            if photos:
                start = PostMedia.objects.filter(feed_item=item).count()
                for idx, f in enumerate(photos):
                    PostMedia.objects.create(
                        feed_item=item,
                        image=f,
                        order=start + idx,
                        alt_text="",
                    )

            messages.success(request, "Posted ✈️")
            return redirect("terminal:feed")

        messages.error(request, "Please correct the errors below.")
    else:
        initial = {}
        if prefill_place:
            # IMPORTANT: ModelChoiceField expects the PK for initial
            initial["place"] = prefill_place.pk
        form = FeedItemForm(user=request.user, initial=initial)

    return render(
        request,
        "terminal/compose.html",
        {
            "form": form,
            "is_edit": False,
            "post": None,
            "prefill_place": prefill_place,  # for the visible search input value in the template
        },
    )


def post_detail(request, post_id: int):
    post_qs = (
        FeedItem.objects.filter(pk=post_id)
        .select_related("user", "review", "trip", "place")
        .prefetch_related("comments__author", "media")
    )

    if request.user.is_authenticated:
        post_qs = post_qs.annotate(
            has_cheered=Exists(
                Reaction.objects.filter(
                    user=request.user,
                    feed_item=OuterRef("pk"),
                    kind=Reaction.Kind.CHEER,
                )
            ),
            has_packed=Exists(
                Save.objects.filter(user=request.user, feed_item=OuterRef("pk"))
            ),
        )

    post = get_object_or_404(post_qs)
    return render(request, "terminal/post_detail.html", {"post": post, "comment_form": CommentForm()})


@login_required
def post_edit(request, post_id: int):
    post = get_object_or_404(
        FeedItem.objects.select_related("place").prefetch_related("media"),
        pk=post_id,
    )

    if not (request.user == post.user or request.user.is_staff):
        return HttpResponseForbidden("Not allowed")

    if request.method == "POST":
        form = FeedItemForm(request.POST, request.FILES, instance=post, user=request.user)
        if form.is_valid():
            form.save()

            photos = request.FILES.getlist("photos") or []
            if photos:
                start = PostMedia.objects.filter(feed_item=post).count()
                for idx, f in enumerate(photos):
                    PostMedia.objects.create(
                        feed_item=post,
                        image=f,
                        order=start + idx,
                        alt_text="",
                    )

            messages.success(request, "Post updated ✏️")
            return redirect("terminal:post_detail", post_id=post.id)

        messages.error(request, "Please correct the errors below.")
    else:
        form = FeedItemForm(instance=post, user=request.user)

    return render(request, "terminal/compose.html", {"form": form, "is_edit": True, "post": post})


@login_required
@require_POST
def post_delete(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)
    if not (request.user == post.user or request.user.is_staff):
        return HttpResponseForbidden("Not allowed")
    post.delete()
    messages.success(request, "Post deleted 🗑️")
    return redirect("terminal:feed")


@login_required
@require_POST
def like_toggle(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)
    reaction, created = Reaction.objects.get_or_create(
        user=request.user,
        feed_item=post,
        kind=Reaction.Kind.CHEER,
    )
    if not created:
        reaction.delete()
    return HttpResponseRedirect(request.META.get("HTTP_REFERER", reverse("terminal:feed")))


@login_required
@require_POST
def save_toggle(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)
    obj, created = Save.objects.get_or_create(user=request.user, feed_item=post)
    if not created:
        obj.delete()
    return HttpResponseRedirect(request.META.get("HTTP_REFERER", reverse("terminal:feed")))


@login_required
@require_POST
def like_ajax(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)

    reaction, created = Reaction.objects.get_or_create(
        user=request.user,
        feed_item=post,
        kind=Reaction.Kind.CHEER,
    )

    if not created:
        reaction.delete()
        status = "unliked"
    else:
        status = "liked"

    likes_count = Reaction.objects.filter(feed_item=post, kind=Reaction.Kind.CHEER).count()
    return JsonResponse({"status": status, "likes": likes_count})


@login_required
@require_POST
def save_ajax(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)

    obj, created = Save.objects.get_or_create(user=request.user, feed_item=post)
    if not created:
        obj.delete()
        status = "unsaved"
    else:
        status = "saved"

    return JsonResponse({"status": status})


@login_required
@require_POST
def comment(request, post_id: int):
    post = get_object_or_404(FeedItem, pk=post_id)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        c: Comment = form.save(commit=False)
        c.feed_item = post
        c.author = request.user
        c.save()
    else:
        messages.error(request, "Please enter a valid comment.")
    return HttpResponseRedirect(request.META.get("HTTP_REFERER", reverse("terminal:post_detail", args=[post.id])))


@login_required
def follow_toggle(request, public_slug: str):
    User = get_user_model()
    target = get_object_or_404(User.objects.select_related("profile"), profile__public_slug=public_slug)

    if target == request.user:
        messages.info(request, "You already trail yourself 😅")
        return redirect("terminal:feed")

    obj, created = Follow.objects.get_or_create(follower=request.user, following=target)
    if not created:
        obj.delete()

    return HttpResponseRedirect(request.META.get("HTTP_REFERER", reverse("terminal:feed")))


@login_required
@require_POST
def post_media_delete(request, media_id: int):
    media = get_object_or_404(PostMedia.objects.select_related("feed_item"), pk=media_id)
    post = media.feed_item

    if not (request.user == post.user or request.user.is_staff):
        return JsonResponse({"ok": False, "error": "Not allowed"}, status=403)

    try:
        if media.image:
            media.image.delete(save=False)
    except Exception:
        pass

    media.delete()

    remaining = list(PostMedia.objects.filter(feed_item=post).order_by("order", "id"))
    for idx, m in enumerate(remaining):
        if m.order != idx:
            PostMedia.objects.filter(pk=m.pk).update(order=idx)

    return JsonResponse({"ok": True})


@login_required
@require_POST
def post_media_reorder(request, post_id: int):
    post = get_object_or_404(FeedItem.objects.select_related("user"), pk=post_id)

    if not (request.user == post.user or request.user.is_staff):
        return JsonResponse({"ok": False, "error": "Not allowed"}, status=403)

    try:
        payload = json.loads(request.body.decode("utf-8"))
        order_list = payload.get("order", [])
        order_ids = [int(x) for x in order_list]
    except Exception:
        return JsonResponse({"ok": False, "error": "Invalid JSON"}, status=400)

    qs = PostMedia.objects.filter(feed_item=post)
    existing_ids = set(qs.values_list("id", flat=True))

    if set(order_ids) != existing_ids:
        return JsonResponse(
            {"ok": False, "error": "Order list must include all media ids for this post"},
            status=400,
        )

    for idx, mid in enumerate(order_ids):
        PostMedia.objects.filter(pk=mid, feed_item=post).update(order=idx)

    return JsonResponse({"ok": True})