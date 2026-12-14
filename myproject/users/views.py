import secrets
from datetime import timedelta
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from .serializers import RegisterSerializer, CandidateProfileSerializer, EmployerProfileSerializer, DailyTokenObtainPairSerializer, DailyTokenRefreshSerializer

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .models import Candidate, Employer, EmailOTP
from.permissions import IsCandidate

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
from services.resume_parser import extract_resume_text
from services.resume_section_parser import (split_resume_sections, extract_candidate_profile, validate_candidate_profile, 
                                            calculate_profile_completeness, calculate_extraction_confidence,analyze_resume)

User = get_user_model()


class RegisterAPI(generics.CreateAPIView):

    queryset = User.objects.all()

    serializer_class = RegisterSerializer

    permission_classes = [AllowAny]



class LoginAPI(TokenObtainPairView):

    permission_classes = [AllowAny]
    serializer_class = DailyTokenObtainPairSerializer




class LogoutAPI(APIView):

    permission_classes= [IsAuthenticated]

    def post(self, request):
        refresh_token = request.data.get('refresh')

        if not refresh_token:
            return Response(
                {'error': 'Refresh token is required '},
                status= status.HTTP_400_BAD_REQUEST
            )
        try:
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response(
                {'message': 'Logout successful.'},
                status=status.HTTP_200_OK
            )

        except TokenError:
            return Response(
                {'error': 'Invalid or expired refresh token.'},
                status=status.HTTP_400_BAD_REQUEST
            )


class DailyTokenRefreshAPI(TokenRefreshView):
    serializer_class = DailyTokenRefreshSerializer

class ProfileAPI(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        user = request.user

        return Response({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'role': user.role,
        })


class SendOTPAPI(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        email = request.data.get('email', '').strip().lower()

        # Validate email
        if not email:
            return Response({
                "success": False,
                "message": "Email is required."
            }, status=400)

        User = get_user_model()

        user = User.objects.filter(
            email__iexact=email,
            is_active=True
        ).first()

        # Prevent account enumeration
        response_data = {
            "success": True,
            "message": "If an eligible account exists, an OTP has been sent."
        }

        if not user:
            return Response(response_data, status=200)

        # Generate 6-digit OTP
        otp = str(secrets.randbelow(900000) + 100000)

        # Invalidate previous OTPs
        EmailOTP.objects.filter(
            user=user,
            is_used=False
        ).update(is_used=True)

        # Save hashed OTP
        otp_record = EmailOTP.objects.create(
            user=user,
            otp_hash=make_password(otp),
            expires_at=timezone.now() + timedelta(minutes=5)
        )

        # Send OTP through email
        try:

            send_mail(
                subject="ZecPath Login OTP",

                message=f"""
Hello {user.username},

Your ZecPath login OTP is: {otp}

This OTP expires in 5 minutes.

Do not share this OTP with anyone.
""",

                from_email=None,

                recipient_list=[user.email],

                fail_silently=False
            )

        except Exception:

            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])

            return Response({
                "success": False,
                "message": "Unable to send OTP. Please try again."
            }, status=503)

        return Response(response_data, status=200)


class VerifyOTPAPI(APIView):

    permission_classes = [AllowAny]

    def post(self, request):

        email = request.data.get('email', '').strip().lower()
        otp = request.data.get('otp', '').strip()

        # Validate input
        if not email or not otp:
            return Response({
                "success": False,
                "message": "Email and OTP are required."
            }, status=400)

        if not otp.isdigit() or len(otp) != 6:
            return Response({
                "success": False,
                "message": "Invalid OTP."
            }, status=400)

        User = get_user_model()

        user = User.objects.filter(
            email__iexact=email,
            is_active=True
        ).first()

        if not user:
            return Response({
                "success": False,
                "message": "Invalid or expired OTP."
            }, status=400)

        # Get latest unused OTP
        otp_record = EmailOTP.objects.filter(
            user=user,
            is_used=False
        ).order_by('-created_at').first()

        if not otp_record:
            return Response({
                "success": False,
                "message": "Invalid or expired OTP."
            }, status=400)

        # Check maximum attempts
        if otp_record.attempts >= 5:

            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])

            return Response({
                "success": False,
                "message": "Maximum OTP attempts exceeded."
            }, status=400)

        # Check expiry
        if timezone.now() >= otp_record.expires_at:

            otp_record.is_used = True
            otp_record.save(update_fields=['is_used'])

            return Response({
                "success": False,
                "message": "OTP has expired."
            }, status=400)

        # Verify OTP hash
        if not check_password(otp, otp_record.otp_hash):

            otp_record.attempts += 1
            otp_record.save(update_fields=['attempts'])

            return Response({
                "success": False,
                "message": "Incorrect OTP."
            }, status=400)

        # Mark OTP as used
        otp_record.is_used = True
        otp_record.save(update_fields=['is_used'])

        # Mark email as verified
        if hasattr(user, 'is_verified'):
            user.is_verified = True
            user.save(update_fields=['is_verified'])

        # Generate JWT
        refresh = RefreshToken.for_user(user)

        return Response({
            "success": True,
            "message": "Login successful.",

            "user": {
                "id": user.id,
                "email": user.email,
                "role": user.role
            },

            "tokens": {
                "refresh": str(refresh),
                "access": str(refresh.access_token)
            }

        }, status=200)



class CandidateProfileAPI(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        if request.user.role == User.ADMIN:
            profile = Candidate.objects.filter(is_deleted=False)
            serializer = CandidateProfileSerializer(
                profile,
                many=True
            )

            return Response(serializer.data)

        if request.user.role != User.CANDIDATE:
            return Response(
                {
                    'error: only candidate can access.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            profile = Candidate.objects.get(
                user= request.user,
                is_deleted= False
            )
        except Candidate.DoesNotExist:
            return Response(
                {
                    'error: candidate profile cannot found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )
        serializer = CandidateProfileSerializer(profile)

        return Response(serializer.data)


    def put(self, request):

        if request.user.role == User.ADMIN:

            profile_id = request.data.get('profile_id')

            if not profile_id:
                return Response(
                    {
                        'error': 'profile_id is required for admin.'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                profile = Candidate.objects.get(
                    id=profile_id,
                    is_deleted=False
                )
            except Candidate.DoesNotExist:
                return Response(
                    {
                        'error': 'Candidate profile not found.'
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

        elif request.user.role == User.CANDIDATE:

            try:
                profile = Candidate.objects.get(
                    user=request.user,
                    is_deleted=False
                )
            except Candidate.DoesNotExist:
                return Response(
                    {
                        'error': 'Candidate profile not found.'
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

        else:
            return Response(
                {
                    'error': 'You do not have permission to update this profile.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        serializer = CandidateProfileSerializer(
            profile,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()

            return Response(serializer.data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )


    def delete(self, request):
        if request.user.role != User.CANDIDATE:
            return Response(
                {
                    'error': 'Only candidates can delete their profile.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            profile = Candidate.objects.get(
                user=request.user,
                is_deleted=False
            )
        except Candidate.DoesNotExist:
            return Response(
                {
                    'error': 'Candidate profile not found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        profile.is_deleted = True
        profile.save()

        return Response(
            {
                'message': 'Candidate profile deleted successfully.'
            },
            status=status.HTTP_200_OK
        )

        


class EmployerProfileAPI(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        if request.user.role == User.ADMIN:
            profiles = Employer.objects.filter(is_deleted=False)

            serializer = EmployerProfileSerializer(
                profiles,
                many=True
            )

            return Response(serializer.data)

        if request.user.role != User.EMPLOYER:
            return Response(
                {
                    'error': 'Only employers can access this profile.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            profile = Employer.objects.get(
                user=request.user,
                is_deleted=False
            )
        except Employer.DoesNotExist:
            return Response(
                {
                    'error': 'Employer profile not found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = EmployerProfileSerializer(profile)

        return Response(serializer.data)

    def put(self, request):

        if request.user.role == User.ADMIN:

            profile_id = request.data.get('profile_id')

            if not profile_id:
                return Response(
                    {
                        'error': 'profile_id is required for admin.'
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            try:
                profile = Employer.objects.get(
                    id=profile_id,
                    is_deleted=False
                )
            except Employer.DoesNotExist:
                return Response(
                    {
                        'error': 'Employer profile not found.'
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

        elif request.user.role == User.EMPLOYER:

            try:
                profile = Employer.objects.get(
                    user=request.user,
                    is_deleted=False
                )
            except Employer.DoesNotExist:
                return Response(
                    {
                        'error': 'Employer profile not found.'
                    },
                    status=status.HTTP_404_NOT_FOUND
                )

        else:
            return Response(
                {
                    'error': 'You do not have permission to update this profile.'
                },
                    status=status.HTTP_403_FORBIDDEN
            )

        serializer = EmployerProfileSerializer(
            profile,
            data=request.data,
            partial=True
        )

        if serializer.is_valid():
            serializer.save()

            return Response(serializer.data)

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request):

        if request.user.role != User.EMPLOYER:
            return Response(
                {
                    'error': 'Only employers can delete their profile.'
                },
                status=status.HTTP_403_FORBIDDEN
            )

        try:
            profile = Employer.objects.get(
                user=request.user,
                is_deleted=False
            )
        except Employer.DoesNotExist:
            return Response(
                {
                    'error': 'Employer profile not found.'
                },
                status=status.HTTP_404_NOT_FOUND
            )

        profile.is_deleted = True
        profile.save()

        return Response(
            {
                'message': 'Employer profile deleted successfully.'
            },
            status=status.HTTP_200_OK
        )


class ResumeUploadAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):

        # Get candidate profile
        try:
            candidate = request.user.candidate_profile
        except Candidate.DoesNotExist:
            return Response(
                {"error": "Candidate profile not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Check whether file was provided
        if 'resume' not in request.FILES:
            return Response(
                {"error": "Please upload a resume."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Validate resume using serializer
        serializer = CandidateProfileSerializer(
            candidate,
            data=request.data,
            partial=True
        )

        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        # Delete old resume only AFTER new file passes validation
        if candidate.resume:
            candidate.resume.delete(save=False)

        # Save new resume
        serializer.save()

        return Response(
            {
                "message": "Resume uploaded successfully.",
                "data": serializer.data
            },
            status=status.HTTP_200_OK
        )



class ResumeTextExtractionAPI(APIView):

    permission_classes = [IsAuthenticated, IsCandidate]

    def post(self, request):

        try:
            # Get candidate profile
            candidate = request.user.candidate_profile

            # Check whether resume exists
            if not candidate.resume:
                return Response({
                    "success": False,
                    "message": "Please upload your resume first."
                }, status=status.HTTP_400_BAD_REQUEST)

            # Get stored resume path
            resume_path = candidate.resume.path

            # Extract and clean resume text
            extracted_text = extract_resume_text(resume_path)
            analysis_result = analyze_resume(extracted_text)

            if not extracted_text.strip():
                return Response({
                    "success": False,
                    "message": "No readable text found in resume."
                }, status=status.HTTP_400_BAD_REQUEST)

            return Response({
                    "success": True,
                    "message": "Resume parsed successfully.",
                    "file_name": candidate.resume.name,
                    "total_characters": len(extracted_text),

                    **analysis_result,

                    "extracted_text": extracted_text

                }, status=status.HTTP_200_OK)

        except Exception:
            return Response({
                "success": False,
                "message": "Resume parsing failed."
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
