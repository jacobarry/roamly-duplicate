from django.shortcuts import render

# Create your views here.
# accounts/views.py (near your other profile views)

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import LoyaltyMembership
from .forms import LoyaltyMembershipForm

@login_required
def membership_list(request):
    memberships = request.user.loyalty_memberships.all()
    return render(request, 'accounts/membership_list.html', {
        'memberships': memberships
    })

@login_required
def membership_create(request):
    form = LoyaltyMembershipForm(request.POST or None)
    if form.is_valid():
        lm = form.save(commit=False)
        lm.user = request.user
        lm.save()
        return redirect('membership_list')
    return render(request, 'accounts/membership_form.html', {
        'form': form, 'title': 'Add Membership'
    })

@login_required
def membership_edit(request, pk):
    lm = get_object_or_404(LoyaltyMembership, pk=pk, user=request.user)
    form = LoyaltyMembershipForm(request.POST or None, instance=lm)
    if form.is_valid():
        form.save()
        return redirect('membership_list')
    return render(request, 'accounts/membership_form.html', {
        'form': form, 'title': 'Edit Membership'
    })

@login_required
def membership_delete(request, pk):
    lm = get_object_or_404(LoyaltyMembership, pk=pk, user=request.user)
    if request.method == 'POST':
        lm.delete()
        return redirect('membership_list')
    return render(request, 'accounts/membership_confirm_delete.html', {
        'membership': lm
    })

from .forms import LoyaltyMembershipForm
from .models import LoyaltyMembership

@login_required
def loyalty_list(request):
    """Show all of the user’s loyalty memberships."""
    lodges = request.user.loyalty_memberships.all().order_by('-created_at')
    return render(request, 'accounts/loyalty_list.html', {'lodges': lodges})

@login_required
def loyalty_create(request):
    """Add a new loyalty membership."""
    form = LoyaltyMembershipForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        lm = form.save(commit=False)
        lm.user = request.user
        lm.save()
        return redirect('accounts:loyalty_list')
    return render(request, 'accounts/loyalty_form.html', {'form': form})

@login_required
def loyalty_edit(request, pk):
    """Edit an existing loyalty membership."""
    lm = get_object_or_404(LoyaltyMembership, pk=pk, user=request.user)
    form = LoyaltyMembershipForm(request.POST or None, instance=lm)
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('accounts:loyalty_list')
    return render(request, 'accounts/loyalty_form.html', {'form': form, 'editing': True})

@login_required
def loyalty_delete(request, pk):
    """Delete a loyalty membership."""
    lm = get_object_or_404(LoyaltyMembership, pk=pk, user=request.user)
    if request.method == 'POST':
        lm.delete()
        return redirect('accounts:loyalty_list')
    return render(request, 'accounts/loyalty_confirm_delete.html', {'lm': lm})
