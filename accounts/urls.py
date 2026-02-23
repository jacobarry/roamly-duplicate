# accounts/urls.py

from django.urls import path
from . import views

urlpatterns = [
    # Loyalty Memberships
    path('memberships/', views.membership_list,   name='membership_list'),
    path('memberships/add/', views.membership_create, name='membership_create'),
    path('memberships/<int:pk>/edit/', views.membership_edit, name='membership_edit'),
    path('memberships/<int:pk>/delete/', views.membership_delete, name='membership_delete'),
]

app_name = 'accounts'

urlpatterns += [
    path('loyalty/',            views.loyalty_list,   name='loyalty_list'),
    path('loyalty/add/',        views.loyalty_create, name='loyalty_create'),
    path('loyalty/<int:pk>/edit/',   views.loyalty_edit,   name='loyalty_edit'),
    path('loyalty/<int:pk>/delete/', views.loyalty_delete, name='loyalty_delete'),
]
