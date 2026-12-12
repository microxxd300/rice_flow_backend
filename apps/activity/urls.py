from django.urls import path
from .views import (
    ActivityModulesView, ChangeLogView, FarmerNoticeListView, NoticeReadAllView, NoticeReadView,
    NoticeUnreadCountView,
)

urlpatterns = [
    path('changes/', ChangeLogView.as_view(),        name='activity-changes'),
    path('modules/', ActivityModulesView.as_view(),  name='activity-modules'),
    path('notices/', FarmerNoticeListView.as_view(), name='activity-notices'),
    path('notices/unread-count/', NoticeUnreadCountView.as_view(), name='activity-notices-unread'),
    path('notices/read-all/',     NoticeReadAllView.as_view(),     name='activity-notices-read-all'),
    path('notices/<int:pk>/read/', NoticeReadView.as_view(),       name='activity-notice-read'),
]
