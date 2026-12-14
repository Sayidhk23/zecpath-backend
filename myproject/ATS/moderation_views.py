
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from ATS.models import Job, JobReport, AccountFlag
from users.models import CustomUser
from users.permissions import IsAdmin
from services.audit_service import log_admin_action

class JobReportAPI(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, job_id):

        job = get_object_or_404(
            Job,
            id=job_id,
            is_active=True
        )

        reason = request.data.get("reason", "").strip()

        if not reason:
            return Response({
                "success": False,
                "message": "Report reason is required."
            }, status=status.HTTP_400_BAD_REQUEST)

        if job.employer.user_id == request.user.id:
            return Response({
                "success": False,
                "message": "You cannot report your own job."
            }, status=status.HTTP_403_FORBIDDEN)

        report = JobReport.objects.create(
            job=job,
            reported_by=request.user,
            reason=reason
        )
        log_admin_action(
            admin=request.user,
            action="job_reported",
            target_type="JobReport",
            target_id=report.id,
            description=f"Job reported: {job.title}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Job reported successfully.",
            "report": {
                "id": report.id,
                "job_id": job.id,
                "job_title": report.job_title_snapshot,
                "reason": report.reason,
                "status": report.status
            }
        }, status=status.HTTP_201_CREATED)


class AdminJobReportsAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):

        reports = JobReport.objects.select_related(
            "job",
            "reported_by",
            "reviewed_by"
        ).order_by("-created_at")

        report_data = []

        for report in reports:

            report_data.append({
                "id": report.id,
                "job_id": report.job_id,
                "job_title": report.job_title_snapshot,
                "reported_by": (
                    report.reported_by.email
                    if report.reported_by else None
                ),
                "reason": report.reason,
                "status": report.status,
                "admin_note": report.admin_note,
                "created_at": report.created_at,
                "reviewed_by": (
                    report.reviewed_by.email
                    if report.reviewed_by else None
                )
            })

        return Response({
            "success": True,
            "total_reports": len(report_data),
            "reports": report_data
        }, status=status.HTTP_200_OK)


class AdminReviewJobReportAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, report_id):

        report = get_object_or_404(
            JobReport,
            id=report_id
        )

        new_status = request.data.get("status")
        admin_note = request.data.get("admin_note", "").strip()

        allowed_statuses = [
            "reviewed",
            "action_taken",
            "dismissed"
        ]

        if new_status not in allowed_statuses:
            return Response({
                "success": False,
                "message": "Invalid report status."
            }, status=status.HTTP_400_BAD_REQUEST)

        if new_status == "action_taken" and report.job_id:
            report.job.is_active = False
            report.job.save(
                update_fields=["is_active", "updated_at"]
            )

        report.status = new_status
        report.admin_note = admin_note
        report.reviewed_by = request.user

        report.save(update_fields=[
            "status",
            "admin_note",
            "reviewed_by",
            "updated_at"
        ])

        log_admin_action(
            admin=request.user,
            action="job_report_reviewed",
            target_type="JobReport",
            target_id=report.id,
            description=f"Reviewed job report: {report.job_title_snapshot}. Status: {report.status}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Job report reviewed successfully.",
            "report_id": report.id,
            "status": report.status,
            "admin_note": report.admin_note
        }, status=status.HTTP_200_OK)


class AdminFlagAccountAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, user_id):

        user = get_object_or_404(
            CustomUser,
            id=user_id
        )

        if user.role == CustomUser.ADMIN:
            return Response({
                "success": False,
                "message": "Admin accounts cannot be flagged through this API."
            }, status=status.HTTP_403_FORBIDDEN)

        reason = request.data.get("reason", "").strip()

        if not reason:
            return Response({
                "success": False,
                "message": "Flag reason is required."
            }, status=status.HTTP_400_BAD_REQUEST)

        flag = AccountFlag.objects.create(
            user=user,
            flagged_by=request.user,
            reason=reason
        )

        log_admin_action(
            admin=request.user,
            action="account_flagged",
            target_type="AccountFlag",
            target_id=flag.id,
            description=f"Account flagged: {user.email}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Account flagged successfully.",
            "flag": {
                "id": flag.id,
                "user_id": user.id,
                "email": user.email,
                "reason": flag.reason,
                "status": flag.status
            }
        }, status=status.HTTP_201_CREATED)


class AdminAccountFlagsAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):

        flags = AccountFlag.objects.select_related(
            "user",
            "flagged_by"
        ).order_by("-created_at")

        flag_data = []

        for flag in flags:

            flag_data.append({
                "id": flag.id,
                "user_id": flag.user_id,
                "email": (
                    flag.user.email
                    if flag.user else None
                ),
                "reason": flag.reason,
                "status": flag.status,
                "admin_note": flag.admin_note,
                "flagged_by": (
                    flag.flagged_by.email
                    if flag.flagged_by else None
                ),
                "created_at": flag.created_at
            })

        return Response({
            "success": True,
            "total_flags": len(flag_data),
            "flags": flag_data
        }, status=status.HTTP_200_OK)


class AdminUpdateAccountFlagAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, flag_id):

        flag = get_object_or_404(
            AccountFlag,
            id=flag_id
        )

        new_status = request.data.get("status")
        admin_note = request.data.get("admin_note", "").strip()

        allowed_statuses = [
            "under_review",
            "cleared"
        ]

        if new_status not in allowed_statuses:
            return Response({
                "success": False,
                "message": "Invalid account flag status."
            }, status=status.HTTP_400_BAD_REQUEST)

        flag.status = new_status
        flag.admin_note = admin_note

        flag.save(update_fields=[
            "status",
            "admin_note",
            "updated_at"
        ])

        log_admin_action(
            admin=request.user,
            action="account_flag_updated",
            target_type="AccountFlag",
            target_id=flag.id,
            description=f"Account flag updated. Status: {flag.status}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Account flag updated successfully.",
            "flag_id": flag.id,
            "user_id": flag.user_id,
            "status": flag.status,
            "admin_note": flag.admin_note
        }, status=status.HTTP_200_OK)
