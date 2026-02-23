# admin_dashboard/urls.py

from django.urls import path
from .views import (
    admin_dashboard,
    approvals_view,
    approve_review,
    reject_review,
    dashboard_home,  # Optional test route
)

urlpatterns = [
    path('', admin_dashboard, name='admin_dashboard'),
    path('home/', dashboard_home, name='dashboard_home'),  # Optional dev/test route
    path('approvals/', approvals_view, name='admin_approvals'),
    path('approve/<int:review_id>/', approve_review, name='approve_review'),
    path('reject/<int:review_id>/', reject_review, name='reject_review'),
]
