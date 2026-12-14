
from datetime import datetime

from django.db.models import Count
from django.db.models.functions import TruncMonth
from django.utils import timezone

from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from users.models import CustomUser
from ATS.models import Job, Application
from users.permissions import IsAdmin
from services.audit_service import log_admin_action

class AdminMonitoringAPI(APIView):

    permission_classes = [IsAuthenticated, IsAdmin]

    def get(self, request):

        now = timezone.localtime()

        # Calculate the starting month (six months including current month)
        start_index = now.year * 12 + now.month - 1 - 5
        start_year, start_month = divmod(start_index, 12)
        start_month += 1

        start_date = now.replace(
            year=start_year,
            month=start_month,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0
        )

        # Generate six month labels
        months = []

        for offset in range(6):
            index = start_index + offset
            year, month = divmod(index, 12)
            months.append(f"{year}-{month + 1:02d}")

        # 1. Monthly user growth
        user_data = {
            month: {
                "total": 0,
                "candidates": 0,
                "employers": 0,
                "admins": 0
            }
            for month in months
        }

        user_growth = (
            CustomUser.objects
            .filter(created_at__gte=start_date)
            .annotate(month=TruncMonth("created_at"))
            .values("month", "role")
            .annotate(total=Count("id"))
            .order_by("month")
        )

        for item in user_growth:

            month = item["month"].strftime("%Y-%m")
            role = item["role"]
            count = item["total"]

            if month in user_data:
                user_data[month]["total"] += count

                if role == "candidate":
                    user_data[month]["candidates"] += count

                elif role == "employer":
                    user_data[month]["employers"] += count

                elif role == "admin":
                    user_data[month]["admins"] += count

        # 2. Monthly job posting activity
        job_data = {
            month: 0 for month in months
        }

        job_activity = (
            Job.objects
            .filter(created_at__gte=start_date)
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(total=Count("id"))
            .order_by("month")
        )

        for item in job_activity:
            month = item["month"].strftime("%Y-%m")

            if month in job_data:
                job_data[month] = item["total"]

        # 3. Monthly application activity
        application_data = {
            month: 0 for month in months
        }

        application_activity = (
            Application.objects
            .filter(applied_at__gte=start_date)
            .annotate(month=TruncMonth("applied_at"))
            .values("month")
            .annotate(total=Count("id"))
            .order_by("month")
        )

        for item in application_activity:
            month = item["month"].strftime("%Y-%m")

            if month in application_data:
                application_data[month] = item["total"]

        # 4. Job status statistics
        job_status = (
            Job.objects
            .values("status")
            .annotate(total=Count("id"))
        )

        # 5. Application status statistics
        application_status = (
            Application.objects
            .values("status")
            .annotate(total=Count("id"))
        )

        return Response({

            "success": True,

            "message": "Platform monitoring data retrieved successfully.",

            "monitoring": {

                "user_growth": [
                    {
                        "month": month,
                        **user_data[month]
                    }
                    for month in months
                ],

                "job_activity": [
                    {
                        "month": month,
                        "total_jobs_posted": job_data[month]
                    }
                    for month in months
                ],

                "application_activity": [
                    {
                        "month": month,
                        "total_applications": application_data[month]
                    }
                    for month in months
                ],

                "job_status": list(job_status),

                "application_status": list(application_status)

            }

        }, status=status.HTTP_200_OK)
