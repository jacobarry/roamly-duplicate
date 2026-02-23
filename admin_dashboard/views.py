# admin_dashboard/views.py

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Sum, Avg
from django.utils.timezone import now, timedelta
from django.http import HttpResponse

from reviews.models import Review
from users.models import Profile
from django.db.models.functions import Length
from django.contrib.auth.decorators import user_passes_test


# -------------------------------------------------------------------
# 📊 Admin Dashboard Overview
# -------------------------------------------------------------------

def is_admin(user):
    return user.is_staff


@staff_member_required
def admin_dashboard(request):
    # Review stats
    total_reviews = Review.objects.count()
    approved_reviews = Review.objects.filter(status='approved').count()
    pending_reviews_qs = Review.objects.filter(status='pending')
    avg_rating = Review.objects.aggregate(Avg('rating'))['rating__avg'] or 0

    # Engagement metrics
    total_upvotes = Review.objects.aggregate(Sum('upvotes'))['upvotes__sum'] or 0
    total_downvotes = Review.objects.aggregate(Sum('downvotes'))['downvotes__sum'] or 0
    avg_review_length = Review.objects.aggregate(avg_length=Avg(Length('content')))['avg_length'] or 0
    active_users = Profile.objects.filter(user__review__created_at__gte=now() - timedelta(days=30)).distinct().count()

    # User stats
    total_users = Profile.objects.count()
    percent_free = 0.6
    percent_roamly = 0.3
    percent_pro = 0.1
    utilization_rate = 0.75

    roamly_subs = int(total_users * percent_roamly)
    pro_subs = int(total_users * percent_pro)

    # Revenue
    revenue_roamly = roamly_subs * 10
    revenue_pro = pro_subs * 19
    revenue_total = revenue_roamly + revenue_pro

    # Payouts
    payout_roamly = roamly_subs * 20 * utilization_rate * 0.50
    payout_pro = pro_subs * 25 * utilization_rate * 0.50
    trip_payout_roamly = int(roamly_subs * 0.2) * 5
    trip_payout_pro = int(pro_subs * 0.2) * 5
    total_payouts = payout_roamly + payout_pro + trip_payout_roamly + trip_payout_pro

    # Ops costs
    infra_cost = 2000
    ai_cost = (total_users / 10000) * 3000
    support_cost = 1000
    ops_costs = infra_cost + ai_cost + support_cost

    # Profit
    net_profit = revenue_total - total_payouts - ops_costs
    profit_margin = round((net_profit / revenue_total) * 100, 2) if revenue_total > 0 else 0

    context = {
        'total_reviews': total_reviews,
        'approved_reviews': approved_reviews,
        'pending_reviews': pending_reviews_qs,
        'total_users': total_users,
        'avg_rating': avg_rating,
        'total_upvotes': total_upvotes,
        'total_downvotes': total_downvotes,
        'avg_review_length': avg_review_length,
        'active_users': active_users,

        # Financials
        'revenue_total': revenue_total,
        'total_payouts': total_payouts,
        'ops_costs': ops_costs,
        'net_profit': net_profit,
        'profit_margin': profit_margin,
        'roamly_subs': roamly_subs,
        'pro_subs': pro_subs,
    }

    return render(request, 'admin_dashboard/dashboard.html', context)

# -------------------------------------------------------------------
# ✅ Approvals View (List Pending Reviews)
# -------------------------------------------------------------------

@staff_member_required
def approvals_view(request):
    pending_reviews = Review.objects.filter(status='pending')
    return render(request, 'admin_dashboard/approvals.html', {
        'pending_reviews': pending_reviews
    })

# -------------------------------------------------------------------
# ☑️ Approve or Reject Reviews
# -------------------------------------------------------------------

@staff_member_required
def approve_review(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    review.status = 'approved'
    review.save()
    return redirect('admin_approvals')  # ✅ updated

@staff_member_required
def reject_review(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    review.status = 'rejected'
    review.save()
    return redirect('admin_approvals')  # ✅ updated


# -------------------------------------------------------------------
# 🌐 Dev Test Route (Optional)
# -------------------------------------------------------------------

@staff_member_required
def dashboard_home(request):
    return HttpResponse("Welcome to the admin dashboard!")

@user_passes_test(is_admin)
def approvals_view(request):
    pending_reviews = Review.objects.filter(status='pending')
    return render(request, 'admin_dashboard/approvals.html', {
        'pending_reviews': pending_reviews
    })
