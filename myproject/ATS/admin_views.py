
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from users.models import CustomUser, Employer, Candidate
from ATS.models import Job, Application
from users.permissions import IsAdmin
from services.audit_service import log_admin_action
from ATS.models import AuditLog
from rest_framework.pagination import PageNumberPagination


class AdminApproveEmployerAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, employer_id):

        employer = get_object_or_404(
            Employer,
            id=employer_id,
            is_deleted=False
        )

        employer.is_verified = True
        employer.save(update_fields=["is_verified", "updated_at"])
        print("AUDIT LOG: Employer approval API executed")

        log_admin_action(
        admin=request.user,
        action="employer_approved",
        target_type="Employer",
        target_id=employer.id,
        description=f"Approved employer: {employer.company_name}",
        request=request
    )
        print("AUDIT LOG: Record created successfully")

        return Response({
            "success": True,
            "message": "Employer approved successfully.",
            "employer_id": employer.id,
            "company_name": employer.company_name,
            "is_verified": employer.is_verified
        }, status=status.HTTP_200_OK)


class AdminBlockUserAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, user_id):

        user = get_object_or_404(CustomUser, id=user_id)

        if user.id == request.user.id:
            return Response({
                "success": False,
                "message": "You cannot block your own account."
            }, status=status.HTTP_400_BAD_REQUEST)

        if user.role == CustomUser.ADMIN:
            return Response({
                "success": False,
                "message": "Admin accounts cannot be blocked through this API."
            }, status=status.HTTP_403_FORBIDDEN)

        if not user.is_active:
            return Response({
                "success": False,
                "message": "User is already blocked."
            }, status=status.HTTP_400_BAD_REQUEST)

        user.is_active = False
        user.save(update_fields=["is_active"])

        log_admin_action(
            admin=request.user,
            action="user_blocked",
            target_type="CustomUser",
            target_id=user.id,
            description=f"Blocked user: {user.email}",
            request=request
        )

        return Response({
            "success": True,
            "message": "User blocked successfully.",
            "user_id": user.id,
            "email": user.email,
            "is_active": user.is_active
        }, status=status.HTTP_200_OK)


class AdminUnblockUserAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, user_id):

        user = get_object_or_404(CustomUser, id=user_id)

        if user.role == CustomUser.ADMIN:
            return Response({
                "success": False,
                "message": "Admin accounts cannot be modified through this API."
            }, status=status.HTTP_403_FORBIDDEN)

        if user.is_active:
            return Response({
                "success": False,
                "message": "User is already active."
            }, status=status.HTTP_400_BAD_REQUEST)

        user.is_active = True
        user.save(update_fields=["is_active"])

        log_admin_action(
            admin=request.user,
            action="user_unblocked",
            target_type="CustomUser",
            target_id=user.id,
            description=f"Unblocked user: {user.email}",
            request=request
        )

        return Response({
            "success": True,
            "message": "User unblocked successfully.",
            "user_id": user.id,
            "email": user.email,
            "is_active": user.is_active
        }, status=status.HTTP_200_OK)


class AdminModerateJobAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def patch(self, request, job_id):

        job = get_object_or_404(Job, id=job_id)

        job.is_active = False
        job.save(update_fields=["is_active", "updated_at"])

        log_admin_action(
            admin=request.user,
            action="job_deactivated",
            target_type="Job",
            target_id=job.id,
            description=f"Admin deactivated job: {job.title}",
            request=request
        )

        return Response({
            "success": True,
            "message": "Job deactivated by admin.",
            "job_id": job.id,
            "title": job.title,
            "is_active": job.is_active
        }, status=status.HTTP_200_OK)



class AdminDashboardAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):

        # User statistics
        total_users = CustomUser.objects.count()

        active_users = CustomUser.objects.filter(
            is_active=True
        ).count()

        blocked_users = CustomUser.objects.filter(
            is_active=False
        ).count()

        # Candidate statistics
        total_candidates = Candidate.objects.filter(
            is_deleted=False
        ).count()

        # Employer statistics
        total_employers = Employer.objects.filter(
            is_deleted=False
        ).count()

        pending_employers = Employer.objects.filter(
            is_verified=False,
            is_deleted=False
        ).count()

        approved_employers = Employer.objects.filter(
            is_verified=True,
            is_deleted=False
        ).count()

        # Job statistics
        total_jobs = Job.objects.count()

        active_jobs = Job.objects.filter(
            is_active=True
        ).count()

        inactive_jobs = Job.objects.filter(
            is_active=False
        ).count()

        # Application statistics
        total_applications = Application.objects.count()

        return Response({

            "success": True,

            "message": "Admin dashboard statistics retrieved successfully.",

            "dashboard": {

                "users": {
                    "total": total_users,
                    "active": active_users,
                    "blocked": blocked_users
                },

                "candidates": {
                    "total": total_candidates
                },

                "employers": {
                    "total": total_employers,
                    "pending_approval": pending_employers,
                    "approved": approved_employers
                },

                "jobs": {
                    "total": total_jobs,
                    "active": active_jobs,
                    "inactive": inactive_jobs
                },

                "applications": {
                    "total": total_applications
                }

            }

        }, status=status.HTTP_200_OK)



class AdminAuditLogsAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):

        queryset = AuditLog.objects.select_related("admin").all()

        # Filter by action
        action = request.query_params.get("action")
        if action:
            queryset = queryset.filter(action=action)

        # Filter by target type
        target_type = request.query_params.get("target_type")
        if target_type:
            queryset = queryset.filter(target_type=target_type)

        # Filter by admin ID
        admin_id = request.query_params.get("admin_id")
        if admin_id:
            queryset = queryset.filter(admin_id=admin_id)

        # Pagination
        paginator = PageNumberPagination()
        paginator.page_size = 20
        paginator.page_size_query_param = "page_size"
        paginator.max_page_size = 100

        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self
        )

        logs = [
            {
                "id": log.id,
                "admin_id": log.admin_id,
                "admin_email": log.admin.email if log.admin else None,
                "action": log.action,
                "target_type": log.target_type,
                "target_id": log.target_id,
                "description": log.description,
                "ip_address": log.ip_address,
                "created_at": log.created_at.isoformat()
            }
            for log in page
        ]

        return Response({
            "success": True,
            "count": paginator.page.paginator.count,
            "next": paginator.get_next_link(),
            "previous": paginator.get_previous_link(),
            "logs": logs
        }, status=status.HTTP_200_OK)
