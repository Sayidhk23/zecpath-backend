from django.shortcuts import render, get_object_or_404
from django.db import IntegrityError, transaction
from django.core.files.base import ContentFile
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework import generics

from rest_framework.filters import SearchFilter
from django_filters.rest_framework import DjangoFilterBackend
from .pagination import JobPagination
from rest_framework.exceptions import ValidationError

from .models import Job, Application, ApplicationStatusHistory, SavedJob, Interview
from .serializers import JobSerializer, ApplicationSerializer
from services.job_service import create_job
from rest_framework.permissions import IsAuthenticated, AllowAny
from .permissions import  IsJobOwnerOrAdmin
from users.permissions import IsAdmin, IsCandidate, IsEmployer
from django.contrib.auth import get_user_model
from django.db.models import Q
from ATS.workflow import validate_status_transition

User = get_user_model()



class JobListAPI(APIView):

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]

        if self.request.method == "POST":
            return [IsAuthenticated(), IsEmployer()]

        return [IsAuthenticated()]

    def get(self, request):
        # Show only active, published jobs
        jobs = Job.objects.filter(
            status="published",
            is_active=True
        ).select_related(
            "employer"
        ).order_by("-created_at")

        # Filter by keyword
        search_term = request.query_params.get("search")

        if search_term:
            jobs = jobs.filter(
                Q(title__icontains=search_term)
                | Q(description__icontains=search_term)
                | Q(department__icontains=search_term)
                | Q(location__icontains=search_term)
                | Q(skills__icontains=search_term)
            )

        # Filter by skills
        skills = request.query_params.get("skills")

        if skills:
            skill_list = [
                skill.strip()
                for skill in skills.split(",")
                if skill.strip()
            ]

            for skill in skill_list:
                jobs = jobs.filter(
                    skills__icontains=skill
                )

        # Filter by location
        location = request.query_params.get("location")

        if location:
            jobs = jobs.filter(
                location__icontains=location
            )

        # Filter by job type
        job_type = request.query_params.get("job_type")

        if job_type:
            jobs = jobs.filter(
                job_type=job_type
            )

        # Filter by minimum required experience
        min_exp = request.query_params.get("min_experience")

        if min_exp is not None:
            try:
                min_exp = int(min_exp)

                if min_exp < 0:
                    return Response(
                        {"error": "Experience cannot be negative."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                jobs = jobs.filter(
                    max_experience__gte=min_exp
                )

            except ValueError:
                return Response(
                    {"error": "min_experience must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST
                )


        # Filter by maximum required experience
        max_exp = request.query_params.get("max_experience")

        if max_exp is not None:
            try:
                max_exp = int(max_exp)

                if max_exp < 0:
                    return Response(
                        {"error": "Experience cannot be negative."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                jobs = jobs.filter(
                    min_experience__lte=max_exp
                )

            except ValueError:
                return Response(
                    {"error": "max_experience must be an integer."},
                    status=status.HTTP_400_BAD_REQUEST
                )

        # Filter by minimum salary
        min_salary = request.query_params.get("min_salary")

        if min_salary is not None:
            try:
                min_salary = float(min_salary)

                if min_salary < 0:
                    return Response(
                        {"error": "Salary cannot be negative."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                jobs = jobs.filter(
                    salary_max__gte=min_salary
                )

            except ValueError:
                return Response(
                    {"error": "min_salary must be a number."},
                    status=status.HTTP_400_BAD_REQUEST
                )


        # Filter by maximum salary
        max_salary = request.query_params.get("max_salary")

        if max_salary is not None:
            try:
                max_salary = float(max_salary)

                if max_salary < 0:
                    return Response(
                        {"error": "Salary cannot be negative."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                jobs = jobs.filter(
                    salary_min__lte=max_salary
                )

            except ValueError:
                return Response(
                    {"error": "max_salary must be a number."},
                    status=status.HTTP_400_BAD_REQUEST
                )    

        # Pagination
        paginator = JobPagination()
        

        paginated_jobs = paginator.paginate_queryset(
            jobs,
            request,
            view=self
        )

        serializer = JobSerializer(
            paginated_jobs,
            many=True
        )

        return paginator.get_paginated_response(
            serializer.data
        )


    def post(self, request):
        serializer = JobSerializer(data=request.data)

        if serializer.is_valid():
            jobs = create_job(serializer.validated_data)
            return Response(
                JobSerializer(jobs).data,
                status=status.HTTP_201_CREATED
            )
        return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
        )

class FeaturedJobListAPI(generics.ListAPIView):
    serializer_class = JobSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Job.objects.filter(
            status="published",
            is_active=True,
            is_featured=True
        ).select_related(
            "employer"
        ).order_by("-created_at")

class LatestJobListAPI(generics.ListAPIView):
    serializer_class = JobSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Job.objects.filter(
            status="published",
            is_active=True
        ).select_related(
            "employer"
        ).order_by("-created_at")[:10]


class EmployerJobCreateAPI(generics.CreateAPIView):
    queryset= Job.objects.all()
    serializer_class= JobSerializer
    permission_classes= [
        IsAuthenticated,
        IsEmployer
    ]
    def perform_create(self, serializer):
        serializer.save(
            employer = self.request.user.employer_profile
        )
        

class CandidateApplyAPI(generics.CreateAPIView):
    serializer_class = ApplicationSerializer

    permission_classes = [
        IsAuthenticated,
        IsCandidate,
    ]

    def get_queryset(self):
        return Application.objects.filter(
            candidate=self.request.user.candidate_profile
        )

    def perform_create(self, serializer):

        candidate = self.request.user.candidate_profile

        # 1. Get the job ID from the request
        job_id = self.request.data.get("job")

        if not job_id:
            raise ValidationError({
                "job": "Job ID is required."
            })

        # 2. Check whether the job exists
        try:
            job = Job.objects.get(id=job_id)
        except (Job.DoesNotExist, ValueError, TypeError):
            raise ValidationError({
                "job": "Invalid job ID or job not found."
            })

        # 3. Check whether the job accepts applications
        if job.status != "published" or not job.is_active:
            raise ValidationError({
                "job": "This job is not accepting applications."
            })

        # 4. Prevent duplicate applications
        if Application.objects.filter(
            candidate=candidate,
            job=job
        ).exists():
            raise ValidationError({
                "job": "You have already applied for this job."
            })

        # 5. Create a separate resume snapshot
        resume_snapshot = None

        if candidate.resume:
            import os
            import uuid

            extension = os.path.splitext(candidate.resume.name)[1]

            candidate.resume.open("rb")

            try:
                resume_content = candidate.resume.read()
            finally:
                candidate.resume.close()

            resume_snapshot = ContentFile(
                resume_content,
                name=f"{uuid.uuid4().hex}{extension}"
            )

        # 6. Save the application
        try:
            with transaction.atomic():
                serializer.save(
                    candidate=candidate,
                    job=job,
                    resume_snapshot=resume_snapshot,
                    status="applied"
                )
        except IntegrityError:
            if resume_snapshot:
                resume_snapshot.close()

            raise ValidationError({
                "job": "You have already applied for this job."
            })

class AdminUserListAPI(APIView):
    permission_classes= [
        IsAuthenticated,
        IsAdmin
    ]
    def get(self, request):
        users = User.objects.all()

        data = [
            {
                'id': user.id,
                'email':user.email,
                'role': user.role,
                'is_active':user.is_active,
            }
            for user in users
        ]

        return Response(data, status=status.HTTP_200_OK)


class JobDetailAPI(generics.RetrieveUpdateDestroyAPIView):

    queryset = Job.objects.all()
    serializer_class = JobSerializer

    permission_classes = [
        IsAuthenticated,
        IsJobOwnerOrAdmin,
    ]


class EmployerJobStatusAPI(APIView):
    permission_classes = [IsAuthenticated, IsEmployer]

    def patch(self, request, pk):
        try:
            job = Job.objects.get(
                pk=pk,
                employer=request.user.employer_profile
            )
        except Job.DoesNotExist:
            return Response(
                {
                    "success": False,
                    "message": "Job not found or you do not own this job."
                },
                status=status.HTTP_404_NOT_FOUND
            )

        is_active = request.data.get("is_active")

        if not isinstance(is_active, bool):
            return Response(
                {
                    "success": False,
                    "message": "is_active must be true or false."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        job.is_active = is_active
        job.save(update_fields=["is_active", "updated_at"])

        return Response(
            {
                "success": True,
                "message": (
                    "Job activated successfully."
                    if is_active
                    else "Job deactivated successfully."
                ),
                "job_id": job.id,
                "is_active": job.is_active
            },
            status=status.HTTP_200_OK
        )


class MyApplicationHistoryAPI(generics.ListAPIView):

    serializer_class = ApplicationSerializer

    permission_classes = [
        IsAuthenticated,
        IsCandidate,
    ]

    def get_queryset(self):
        return (
            Application.objects
            .filter(
                candidate=self.request.user.candidate_profile
            )
            .select_related("job", "candidate")
            .order_by("-applied_at")
        )

class ApplicationDetailAPI(generics.RetrieveAPIView):

    serializer_class = ApplicationSerializer

    permission_classes = [
        IsAuthenticated,
        IsCandidate,
    ]

    lookup_url_kwarg = "application_id"

    def get_queryset(self):
        print("Logged-in user:", self.request.user.id)
        print("Candidate profile:", self.request.user.candidate_profile.id)
        return (
            Application.objects
            .filter(
                candidate=self.request.user.candidate_profile
            )
            .select_related("job", "candidate")
        )

class ApplicationStatusUpdateAPI(APIView):

    permission_classes = [IsAuthenticated, IsEmployer]

    def patch(self, request, application_id):

        new_status = request.data.get("status")
        note = request.data.get("note", "")

        if not new_status:
            return Response(
                {
                    "success": False,
                    "message": "Status is required."
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():

            application = get_object_or_404(
                Application.objects.select_for_update().select_related(
                    "job",
                    "job__employer"
                ),
                id=application_id
            )

            # Verify that the logged-in employer owns this job.
            if application.job.employer.user_id != request.user.id:
                return Response(
                    {
                        "success": False,
                        "message": "You cannot update applications for another employer's job."
                    },
                    status=status.HTTP_403_FORBIDDEN
                )

            old_status = application.status

            # Validate the requested transition.
            validate_status_transition(
                old_status,
                new_status
            )

            # Update the application.
            application.status = new_status
            application.save(update_fields=["status"])

            # Record the status change.
            ApplicationStatusHistory.objects.create(
                application=application,
                old_status=old_status,
                new_status=new_status,
                changed_by=request.user,
                note=note
            )

        return Response(
            {
                "success": True,
                "message": "Application status updated successfully.",
                "application_id": application.id,
                "old_status": old_status,
                "new_status": new_status
            },
            status=status.HTTP_200_OK
        )


class EmployerJobDashboardAPI(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        # Check employer role
        if request.user.role != "employer":
            return Response(
                {
                    "success": False,
                    "message": "Only employers can access this dashboard."
                },
                status=status.HTTP_403_FORBIDDEN
            )

        # Get the logged-in employer's jobs only
        jobs = Job.objects.filter(
            employer=request.user.employer_profile
        ).order_by("-id")

        # Prepare response
        data = []

        for job in jobs:
            data.append({
                "id": job.id,
                "title": job.title,
                "department": job.department,
                "location": job.location,
                "is_active": job.is_active,
            })

        return Response(
            {
                "success": True,
                "message": "Employer jobs retrieved successfully.",
                "total_jobs": jobs.count(),
                "jobs": data,
            },
            status=status.HTTP_200_OK
        )


class EmployerJobUpdateAPI(APIView):

    permission_classes = [IsAuthenticated, IsEmployer]

    def patch(self, request, job_id):

        try:
            job = Job.objects.get(
                id=job_id,
                employer=request.user.employer_profile
            )

        except Job.DoesNotExist:
            return Response({
                "success": False,
                "message": "Job not found or access denied."
            }, status=status.HTTP_404_NOT_FOUND)

        serializer = JobSerializer(
            job,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():

            serializer.save()

            return Response({
                "success": True,
                "message": "Job updated successfully.",
                "data": serializer.data
            }, status=status.HTTP_200_OK)

        return Response({
            "success": False,
            "message": "Validation failed.",
            "errors": serializer.errors
        }, status=status.HTTP_400_BAD_REQUEST)


class EmployerApplicantListAPI(APIView):

    permission_classes = [IsAuthenticated, IsEmployer]

    def get(self, request, job_id):

        # Verify job ownership
        try:
            job = Job.objects.get(
                id=job_id,
                employer__user_id=request.user.id
            )
        except Job.DoesNotExist:
            return Response({
                "success": False,
                "message": "Job not found or access denied."
            }, status=status.HTTP_404_NOT_FOUND)

        # Get applicants for this job
        applications = Application.objects.filter(
            job=job
        ).select_related(
            "candidate",
            "candidate__user",
            "job"
        ).order_by("-applied_at")

        # Filter by ATS stage
        stage = request.query_params.get("stage")

        if stage:
            applications = applications.filter(
                status__iexact=stage
            )

        # Search candidates by name or email
        search = request.query_params.get("search")

        if search:
            applications = applications.filter(
                Q(candidate__user__first_name__icontains=search) |
                Q(candidate__user__last_name__icontains=search) |
                Q(candidate__user__email__icontains=search)
            )

        serializer = ApplicationSerializer(
            applications,
            many=True
        )

        return Response({
            "success": True,
            "message": "Applicants retrieved successfully.",
            "job_id": job.id,
            "job_title": job.title,
            "total_applicants": applications.count(),
            "applicants": serializer.data
        }, status=status.HTTP_200_OK)


class EmployerCloseHiringAPI(APIView):

    permission_classes = [IsAuthenticated, IsEmployer]

    def patch(self, request, job_id):

        try:
            job = Job.objects.get(
                id=job_id,
                employer__user_id=request.user.id
            )

        except Job.DoesNotExist:
            return Response({
                "success": False,
                "message": "Job not found or access denied."
            }, status=status.HTTP_404_NOT_FOUND)

        # Check whether already closed
        if job.status == "closed":
            return Response({
                "success": False,
                "message": "Hiring is already closed."
            }, status=status.HTTP_400_BAD_REQUEST)

        # Close hiring
        job.status = "closed"
        job.is_active = False

        job.save(update_fields=["status", "is_active"])

        return Response({
            "success": True,
            "message": "Hiring closed successfully.",
            "job_id": job.id,
            "job_title": job.title,
            "status": job.status,
            "is_active": job.is_active
        }, status=status.HTTP_200_OK)


class EmployerDashboardAnalyticsAPI(APIView):

    permission_classes = [IsAuthenticated, IsEmployer]

    def get(self, request):

        # Get only the logged-in employer's jobs
        jobs = Job.objects.filter(
            employer__user_id=request.user.id
        )

        # Get applications belonging to those jobs
        applications = Application.objects.filter(
            job__employer__user_id=request.user.id
        )

        # Job statistics
        total_jobs = jobs.count()

        active_jobs = jobs.filter(
            is_active=True
        ).count()

        closed_jobs = jobs.filter(
            status="closed"
        ).count()

        # Application statistics
        total_applications = applications.count()

        shortlisted = applications.filter(
            status__iexact="shortlisted"
        ).count()

        rejected = applications.filter(
            status__iexact="rejected"
        ).count()

        # Calculate shortlist ratio
        if total_applications > 0:
            shortlist_ratio = round(
                (shortlisted / total_applications) * 100,
                2
            )
        else:
            shortlist_ratio = 0

        return Response({
            "success": True,
            "message": "Employer dashboard analytics retrieved successfully.",

            "job_statistics": {
                "total_jobs": total_jobs,
                "active_jobs": active_jobs,
                "closed_jobs": closed_jobs
            },

            "application_statistics": {
                "total_applications": total_applications,
                "shortlisted_candidates": shortlisted,
                "rejected_candidates": rejected,
                "shortlist_ratio": shortlist_ratio
            }

        }, status=status.HTTP_200_OK)


class CandidateDashboardAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):

        candidate = request.user.candidate_profile

        applications = Application.objects.filter(
            candidate=candidate
        )

        total_applications = applications.count()

        applied = applications.filter(
            status__iexact="applied"
        ).count()

        shortlisted = applications.filter(
            status__iexact="shortlisted"
        ).count()

        interviews = applications.filter(
            status__iexact="interview"
        ).count()

        rejected = applications.filter(
            status__iexact="rejected"
        ).count()

        return Response({
            "success": True,
            "message": "Candidate dashboard retrieved successfully.",
            "dashboard": {
                "total_applications": total_applications,
                "applied": applied,
                "shortlisted": shortlisted,
                "interviews": interviews,
                "rejected": rejected
            }
        }, status=status.HTTP_200_OK)



class CandidateAppliedJobsAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):

        candidate = request.user.candidate_profile

        applications = Application.objects.filter(
            candidate=candidate
        ).select_related(
            "job"
        ).order_by("-applied_at")

        jobs = []

        for application in applications:

            jobs.append({
                "application_id": application.id,
                "job_id": application.job.id,
                "job_title": application.job.title,
                "department": application.job.department,
                "location": application.job.location,
                "application_status": application.status,
                "applied_at": application.applied_at
            })

        return Response({
            "success": True,
            "message": "Applied jobs retrieved successfully.",
            "total_applications": len(jobs),
            "applications": jobs
        }, status=status.HTTP_200_OK)



class SaveJobAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def post(self, request):

        candidate = request.user.candidate_profile

        job_id = request.data.get("job_id")

        if not job_id:
            return Response({
                "success": False,
                "message": "Job ID is required."
            }, status=status.HTTP_400_BAD_REQUEST)

        try:
            job = Job.objects.get(
                id=job_id,
                is_active=True,
                status="published"
            )
        except Job.DoesNotExist:
            return Response({
                "success": False,
                "message": "Job not found or unavailable."
            }, status=status.HTTP_404_NOT_FOUND)

        saved_job, created = SavedJob.objects.get_or_create(
            candidate=candidate,
            job=job
        )

        if not created:
            return Response({
                "success": False,
                "message": "Job already saved."
            }, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "message": "Job saved successfully.",
            "saved_job_id": saved_job.id,
            "job_id": job.id,
            "job_title": job.title
        }, status=status.HTTP_201_CREATED)

    # This is area we already saved job get see area

    def get(self, request):

        candidate = request.user.candidate_profile

        saved_jobs = SavedJob.objects.filter(
            candidate=candidate
        ).select_related(
            "job"
        ).order_by("-created_at")

        jobs = []

        for saved in saved_jobs:

            jobs.append({
                "saved_job_id": saved.id,
                "job_id": saved.job.id,
                "job_title": saved.job.title,
                "department": saved.job.department,
                "location": saved.job.location,
                "salary": saved.job.salary_min,
                "saved_at": saved.created_at
            })

        return Response({
            "success": True,
            "message": "Saved jobs retrieved successfully.",
            "total_saved_jobs": len(jobs),
            "saved_jobs": jobs
        }, status=status.HTTP_200_OK)



class RemoveSavedJobAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def delete(self, request, saved_job_id):

        candidate = request.user.candidate_profile

        try:
            saved_job = SavedJob.objects.get(
                id=saved_job_id,
                candidate=candidate
            )

        except SavedJob.DoesNotExist:
            return Response({
                "success": False,
                "message": "Saved job not found."
            }, status=status.HTTP_404_NOT_FOUND)

        job_title = saved_job.job.title

        saved_job.delete()

        return Response({
            "success": True,
            "message": "Saved job removed successfully.",
            "job_title": job_title
        }, status=status.HTTP_200_OK)



class CandidateApplicationTrackingAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request, application_id):

        candidate = request.user.candidate_profile

        try:
            application = Application.objects.select_related(
                "job"
            ).get(
                id=application_id,
                candidate=candidate
            )

        except Application.DoesNotExist:
            return Response({
                "success": False,
                "message": "Application not found."
            }, status=status.HTTP_404_NOT_FOUND)

        history = ApplicationStatusHistory.objects.filter(
            application=application
        ).order_by("changed_at")

        timeline = []

        # Initial application event
        timeline.append({
            "status": "Applied",
            "note": "Application submitted",
            "timestamp": application.applied_at
        })

        # Previous status changes
        for record in history:

            timeline.append({
                "old_status": record.old_status,
                "status": record.new_status,
                "note": record.note,
                "timestamp": record.changed_at
            })

        return Response({
            "success": True,
            "message": "Application tracking retrieved successfully.",

            "application": {
                "application_id": application.id,
                "job_id": application.job.id,
                "job_title": application.job.title,
                "department": application.job.department,
                "location": application.job.location,
                "current_status": application.status,
                "applied_at": application.applied_at
            },

            "total_timeline_events": len(timeline),
            "timeline": timeline

        }, status=status.HTTP_200_OK)



class CandidateInterviewListAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):

        candidate = request.user.candidate_profile

        interviews = Interview.objects.filter(
            application__candidate=candidate
        ).select_related(
            "application",
            "application__job"
        ).order_by("-scheduled_at")

        interview_list = []

        for interview in interviews:

            interview_list.append({
                "interview_id": interview.id,
                "application_id": interview.application.id,
                "job_id": interview.application.job.id,
                "job_title": interview.application.job.title,
                "scheduled_at": interview.scheduled_at,
                "interview_type": interview.interview_type,
                "duration_minutes": interview.duration_minutes,
                "meeting_link": interview.meeting_link,
                "location": interview.location,
                "status": interview.status,
                "notes": interview.notes
            })

        return Response({
            "success": True,
            "message": "Candidate interviews retrieved successfully.",
            "total_interviews": len(interview_list),
            "interviews": interview_list
        }, status=status.HTTP_200_OK)


class CandidateRecommendedJobsAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def get(self, request):

        # Get logged-in candidate profile
        candidate = request.user.candidate_profile

        # Read candidate skills
        candidate_skills = {
            skill.strip().casefold()
            for skill in candidate.skills.split(",")
            if skill.strip()
        }

        # Candidate has not added skills
        if not candidate_skills:
            return Response({
                "success": True,
                "message": "Please update your profile skills to get job recommendations.",
                "total_recommendations": 0,
                "recommendations": []
            })

        # Get jobs already applied for
        applied_job_ids = Application.objects.filter(
            candidate=candidate
        ).values_list("job_id", flat=True)

        # Get available jobs
        jobs = Job.objects.filter(
            status="published",
            is_active=True
        ).exclude(
            id__in=applied_job_ids
        )

        recommendations = []

        for job in jobs:

            # Read required job skills
            required_skills = [
                skill.strip()
                for skill in job.skills.split(",")
                if skill.strip()
            ]

            if not required_skills:
                continue

            # Find matching skills
            matching_skills = [
                skill
                for skill in required_skills
                if skill.casefold() in candidate_skills
            ]

            # Calculate match percentage
            match_percentage = round(
                (len(matching_skills) / len(required_skills)) * 100
            )

            # Recommend jobs with at least one matching skill
            if matching_skills:

                recommendations.append({
                    "job_id": job.id,
                    "title": job.title,
                    "department": job.department,
                    "location": job.location,
                    "matching_skills": matching_skills,
                    "total_required_skills": len(required_skills),
                    "match_percentage": match_percentage
                })

        # Highest matching jobs first
        recommendations.sort(
            key=lambda item: item["match_percentage"],
            reverse=True
        )

        return Response({
            "success": True,
            "message": "Recommended jobs retrieved successfully.",
            "total_recommendations": len(recommendations),
            "recommendations": recommendations
        })
    