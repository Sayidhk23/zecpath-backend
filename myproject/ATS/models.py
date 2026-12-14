from django.db import models
from django.conf import settings
from users.models import Employer, Candidate

      
class Job(models.Model):
    JOB_TYPE_CHOICES = [
        ("full_time", "Full-time"),
        ("part_time", "Part-time"),
        ("contract", "Contract"),
        ("internship", "Internship"),
    ]

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("published", "Published"),
        ("closed", "Closed"),
    ]
    employer = models.ForeignKey(Employer, on_delete=models.CASCADE, related_name='job')
    title = models.CharField(max_length=250)
    description = models.TextField(blank=True, default="")
    department = models.TextField()
    skills = models.TextField()
    min_experience = models.PositiveIntegerField(default=0)
    max_experience = models.PositiveIntegerField(default=0)
    location = models.CharField(max_length=250)
    salary_min = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True
    )
    salary_max = models.DecimalField(
        max_digits=12, decimal_places=2,
        null=True, blank=True
    )
    job_type = models.CharField(max_length=20,choices=JOB_TYPE_CHOICES,default="full_time")
    status = models.CharField(max_length=20,choices=STATUS_CHOICES,default="draft")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(
                fields=["status", "is_active", "-created_at"],
                name="job_public_listing_idx"
            ),
            models.Index(
                fields=["job_type", "status", "is_active"],
                name="job_type_status_idx"
            ),
            models.Index(
                fields=["location"],
                name="job_location_idx"
            ),
        ]
    

    def __str__(self):
            return self.title



class Application(models.Model):
    STATUS_CHOICES = [
        ("applied", "Applied"),
        ("under_review", "Under Review"),
        ("shortlisted", "Shortlisted"),
        ("interview", "Interview Scheduled"),
        ("rejected", "Rejected"),
        ("offered", "Offered"),
        ("selected", "Selected"),
    ]
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='application')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='application')
    resume_snapshot = models.FileField( upload_to="application_resumes/", blank=True, null=True )
    applied_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=50, default='applied')

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["candidate", "job"],
                name="unique_candidate_job_application"
            )
        ]

    def __str__(self):
            return f"{self.candidate} - {self.job}"


class ApplicationStatusHistory(models.Model):

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name="status_history")
    old_status = models.CharField( max_length=50, blank=True, default="")
    new_status = models.CharField(max_length=50)
    changed_by = models.ForeignKey("users.CustomUser", on_delete=models.SET_NULL, null=True, blank=True, related_name="application_status_changes")
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.TextField(blank=True)

    def __str__(self):
        return (
            f"Application {self.application_id}: "
            f"{self.old_status} -> {self.new_status}"
        )


class SavedJob(models.Model):

    candidate = models.ForeignKey(
        "users.Candidate",
        on_delete=models.CASCADE,
        related_name="saved_jobs"
    )

    job = models.ForeignKey(
        "ATS.Job",
        on_delete=models.CASCADE,
        related_name="saved_by_candidates"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["candidate", "job"],
                name="unique_candidate_saved_job"
            )
        ]

    def __str__(self):
        return f"{self.candidate} - {self.job.title}"



class Interview(models.Model):

    INTERVIEW_TYPE_CHOICES = [
        ("online", "Online"),
        ("offline", "Offline"),
        ("phone", "Phone"),
    ]

    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("rescheduled", "Rescheduled"),
        ("completed", "Completed"),
        ("cancelled", "Cancelled"),
    ]

    application = models.ForeignKey(
        "ATS.Application",
        on_delete=models.CASCADE,
        related_name="interviews"
    )

    scheduled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scheduled_interviews"
    )

    scheduled_at = models.DateTimeField()

    interview_type = models.CharField(
        max_length=20,
        choices=INTERVIEW_TYPE_CHOICES,
        default="online"
    )

    duration_minutes = models.PositiveSmallIntegerField(
        default=30
    )

    meeting_link = models.URLField(
        blank=True,
        null=True
    )

    location = models.CharField(
        max_length=255,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="scheduled"
    )

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Interview - Application {self.application.id}"



class JobReport(models.Model):

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("reviewed", "Reviewed"),
        ("action_taken", "Action Taken"),
        ("dismissed", "Dismissed"),
    ]

    job = models.ForeignKey(
        Job,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reports"
    )

    job_title_snapshot = models.CharField(
        max_length=250,
        blank=True
    )

    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="submitted_job_reports"
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    admin_note = models.TextField(blank=True)

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_job_reports"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):

        if self.job and not self.job_title_snapshot:
            self.job_title_snapshot = self.job.title

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Report: {self.job_title_snapshot} - {self.status}"



class AccountFlag(models.Model):

    STATUS_CHOICES = [
        ("flagged", "Flagged"),
        ("under_review", "Under Review"),
        ("cleared", "Cleared"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="account_flags"
    )

    flagged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_account_flags"
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="flagged"
    )

    admin_note = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Account flag: {self.user_id} - {self.status}"



class AuditLog(models.Model):

    ACTION_CHOICES = [
        ("employer_approved", "Employer Approved"),
        ("user_blocked", "User Blocked"),
        ("user_unblocked", "User Unblocked"),
        ("job_deactivated", "Job Deactivated"),
        ("job_reported", "Job Reported"),
        ("job_report_reviewed", "Job Report Reviewed"),
        ("account_flagged", "Account Flagged"),
        ("account_flag_updated", "Account Flag Updated"),
    ]

    admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="admin_audit_logs"
    )

    action = models.CharField(
        max_length=50,
        choices=ACTION_CHOICES
    )

    target_type = models.CharField(max_length=50)

    target_id = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    description = models.TextField(blank=True)

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

        indexes = [
            models.Index(
                fields=["action", "-created_at"],
                name="audit_action_date_idx"
            ),
            models.Index(
                fields=["admin", "-created_at"],
                name="audit_admin_date_idx"
            ),
        ]

    def __str__(self):
        return f"{self.action} - {self.admin_id}"
