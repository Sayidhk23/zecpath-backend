from django.urls import path
from .views import (JobListAPI, EmployerJobCreateAPI, CandidateApplyAPI, AdminUserListAPI, JobDetailAPI, EmployerJobStatusAPI, 
                    FeaturedJobListAPI, LatestJobListAPI, MyApplicationHistoryAPI, ApplicationDetailAPI, ApplicationStatusUpdateAPI, 
                    EmployerJobDashboardAPI, EmployerJobUpdateAPI, EmployerApplicantListAPI, EmployerCloseHiringAPI, EmployerDashboardAnalyticsAPI,
                    CandidateDashboardAPI, CandidateAppliedJobsAPI, SaveJobAPI, RemoveSavedJobAPI, CandidateApplicationTrackingAPI, 
                    CandidateInterviewListAPI, CandidateRecommendedJobsAPI)
from ATS.admin_views import (AdminApproveEmployerAPI,AdminBlockUserAPI,AdminUnblockUserAPI,AdminModerateJobAPI,AdminDashboardAPI, AdminAuditLogsAPI)
from ATS.monitoring_views import AdminMonitoringAPI
from ATS.moderation_views import (
    JobReportAPI,
    AdminJobReportsAPI,
    AdminReviewJobReportAPI,
    AdminFlagAccountAPI,
    AdminAccountFlagsAPI,
    AdminUpdateAccountFlagAPI,
)


urlpatterns = [
    path('job/', JobListAPI.as_view(), name= 'job-list'),
    path('job/<int:pk>/',JobDetailAPI.as_view(), name='job-detail',),
    path('employer/job/create/', EmployerJobCreateAPI.as_view(), name='employer-job-create'),
    path('candidate/apply/', CandidateApplyAPI.as_view(), name='candidate-apply'),
    path('admin/user/', AdminUserListAPI.as_view(), name='admin-user'),
    path("job/<int:pk>/status/",EmployerJobStatusAPI.as_view(), name="employer-job-status"),
    path("job/featured/",FeaturedJobListAPI.as_view(),name="featured-jobs"),
    path("job/latest/", LatestJobListAPI.as_view(), name="latest-jobs"),
    path("application/my/", MyApplicationHistoryAPI.as_view(), name="my-application-history"),
    path("application/<int:application_id>/", ApplicationDetailAPI.as_view(), name="application-details"),
    path("application/<int:application_id>/status/", ApplicationStatusUpdateAPI.as_view(), name="application-status-update"),
    path("employer/job/", EmployerJobDashboardAPI.as_view(), name="employer-job-dashboard"),
    path("employer/job/<int:job_id>/update/", EmployerJobUpdateAPI.as_view(), name='employer-job-update'),
    path("employer/job/<int:job_id>/applicants/", EmployerApplicantListAPI.as_view(), name="employer-job-application"),
    path("employer/job/<int:job_id>/close/", EmployerCloseHiringAPI.as_view(), name="employer-job-close"),
    path("employer/dashboard/analytics/", EmployerDashboardAnalyticsAPI.as_view(), name="employer-dashboard-analytics"),
    path("candidate/dashboard/", CandidateDashboardAPI.as_view(), name="candidate-dashboard"),
    path("candidate/applied-jobs/", CandidateAppliedJobsAPI.as_view(), name="candidate-applied-jobs"),
    path("candidate/saved-jobs/", SaveJobAPI.as_view(), name="candidate-saved-jobs"),
    path("candidate/saved-jobs/<int:saved_job_id>/remove/", RemoveSavedJobAPI.as_view(), name="candidate-remove-the-saved-jobs"),
    path("candidate/application/<int:application_id>/tracking/", CandidateApplicationTrackingAPI.as_view(), name="application-tracking"),
    path("candidate/interviews/", CandidateInterviewListAPI.as_view(), name="cadidate-interview"),
    path("candidate/recommended-job/", CandidateRecommendedJobsAPI.as_view(), name="candidate-recommended-job"),

    # Admin Management APIs
    path(
        "admin/employer/<int:employer_id>/approve/",
        AdminApproveEmployerAPI.as_view(),
    ),

    path(
        "admin/user/<int:user_id>/block/",
        AdminBlockUserAPI.as_view(),
    ),

    path(
        "admin/user/<int:user_id>/unblock/",
        AdminUnblockUserAPI.as_view(),
    ),

    path(
        "admin/job/<int:job_id>/moderate/",
        AdminModerateJobAPI.as_view(),
    ),
    path("admin/dashboard/",AdminDashboardAPI.as_view(), name="admin-dashboard"),

    path(
    "admin/monitoring/",
    AdminMonitoringAPI.as_view(),
    ),

    path(
    "job/<int:job_id>/report/",
    JobReportAPI.as_view(),
    ),

    path(
        "admin/reports/",
        AdminJobReportsAPI.as_view(),
    ),

    path(
        "admin/reports/<int:report_id>/review/",
        AdminReviewJobReportAPI.as_view(),
    ),

    path(
    "admin/user/<int:user_id>/flag/",
    AdminFlagAccountAPI.as_view(),
    ),

    path(
        "admin/account-flags/",
        AdminAccountFlagsAPI.as_view(),
    ),

    path(
        "admin/account-flags/<int:flag_id>/update/",
        AdminUpdateAccountFlagAPI.as_view(),
    ),

    path(
    "admin/audit-logs/",
    AdminAuditLogsAPI.as_view(),
    name="admin-audit-logs"
),
]