# accounts/admin.py

from django.contrib import admin
from .models import LoyaltyMembership

@admin.register(LoyaltyMembership)
class LoyaltyMembershipAdmin(admin.ModelAdmin):
    list_display   = (
        'user',
        'program_name',
        'membership_id',
        'status',
        'points_balance',
        'joined_date',
        'created_at',
    )
    list_filter    = ('status', 'program_name')
    search_fields  = ('user__username', 'program_name', 'membership_id')
    ordering       = ('-created_at',)
