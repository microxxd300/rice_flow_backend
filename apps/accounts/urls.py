from django.urls import path
from .views import (
    RegisterView, LoginView, LogoutView, ProfileView, PasswordResetRequestView, PasswordResetConfirmView,
    VerifyEmailRequestView, VerifyEmailConfirmView, ChangePasswordView,
    AdminUserListView, AdminUserDetailView, AdminStatsView, AdminSeasonView, SystemHealthView,
)

urlpatterns = [
    path('register/',     RegisterView.as_view(),       name='register'),
    path('login/',        LoginView.as_view(),           name='login'),
    # POST {"refresh": "..."}: blacklists the refresh token so it can't be used again
    path('logout/',       LogoutView.as_view(),          name='logout'),
    # A new sign-up confirms its email with an emailed 6-digit code (signed in, gated)
    path('verify-email/request/', VerifyEmailRequestView.as_view(), name='verify-email-request'),
    path('verify-email/confirm/', VerifyEmailConfirmView.as_view(), name='verify-email-confirm'),
    # Also how an admin-made account replaces its temporary password
    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('password-reset/request/', PasswordResetRequestView.as_view(), name='password-reset-request'),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('profile/',      ProfileView.as_view(),         name='profile'),
    path('users/',        AdminUserListView.as_view(),   name='admin-users'),
    path('users/<int:pk>/', AdminUserDetailView.as_view(), name='admin-user-detail'),
    path('admin-stats/',  AdminStatsView.as_view(),      name='admin-stats'),
    path('admin-season/', AdminSeasonView.as_view(),     name='admin-season'),
    path('system-health/', SystemHealthView.as_view(),   name='system-health'),
]
