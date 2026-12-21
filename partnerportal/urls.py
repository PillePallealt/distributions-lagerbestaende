from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path(
        "submissions/period/<int:period_id>/edit/",
        views.SubmissionEditView.as_view(),
        name="submission_create",
    ),
    path(
        "submissions/<int:pk>/",
        views.SubmissionDetailView.as_view(),
        name="submission_detail",
    ),
    path(
        "submissions/<int:pk>/edit/",
        views.SubmissionEditView.as_view(),
        name="submission_edit",
    ),
    path(
        "staff/export/",
        views.StaffExportView.as_view(),
        name="staff_export",
    ),
]
