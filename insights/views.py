# insights/views.py
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import Tip, TipVote


def tip_list(request, location=None):
    qs = Tip.objects.all()
    if location:
        qs = qs.filter(location__iexact=location)
    return render(request, "insights/tip_list.html", {
        "tips": qs,
        "location": location,
    })


def tip_detail(request, pk):
    tip = get_object_or_404(Tip, pk=pk)
    return render(request, "insights/tip_detail.html", {"tip": tip})


@login_required
def tip_create(request):
    from .forms import TipForm  # lazy import so app startup never breaks
    form = TipForm(request.POST or None)
    if form.is_valid():
        tip = form.save(commit=False)
        tip.user = request.user
        tip.save()
        return redirect("insights:tip_detail", pk=tip.pk)
    return render(request, "insights/tip_form.html", {"form": form})


@login_required
def tip_edit(request, pk):
    from .forms import TipForm  # lazy import
    tip = get_object_or_404(Tip, pk=pk, user=request.user)
    form = TipForm(request.POST or None, instance=tip)
    if form.is_valid():
        form.save()
        return redirect("insights:tip_detail", pk=tip.pk)
    return render(request, "insights/tip_form.html", {"form": form})


@login_required
def tip_delete(request, pk):
    tip = get_object_or_404(Tip, pk=pk, user=request.user)
    if request.method == "POST":
        tip.delete()
        return redirect("insights:tip_list")
    return render(request, "insights/tip_confirm_delete.html", {"tip": tip})


@login_required
def tip_vote(request, pk):
    tip = get_object_or_404(Tip, pk=pk)
    # toggle upvote
    vote, created = TipVote.objects.get_or_create(user=request.user, tip=tip)
    if not created and vote.is_upvote:
        vote.delete()
        tip.upvotes = TipVote.objects.filter(tip=tip, is_upvote=True).count()
        tip.save(update_fields=["upvotes"])
        return JsonResponse({"upvotes": tip.upvotes, "voted": False})

    vote.is_upvote = True
    vote.save(update_fields=["is_upvote"])
    tip.upvotes = TipVote.objects.filter(tip=tip, is_upvote=True).count()
    tip.save(update_fields=["upvotes"])
    return JsonResponse({"upvotes": tip.upvotes, "voted": True})


def public_home(request):
    """Landing page for Insights (public)."""
    top_tips = Tip.objects.order_by("-upvotes")[:4]
    return render(request, "insights/public_home.html", {"top_tips": top_tips})