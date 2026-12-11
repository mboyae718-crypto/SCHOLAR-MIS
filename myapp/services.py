from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .models import (
    AcademicYear,
    Course,
    CourseEnrollment,
    Enrollment,
    InstructorProfile,
    StudentProfile,
)


def _can_review_course(user, course):
    return (
        user.is_superuser
        or user.has_perm("myapp.change_enrollment")
        or InstructorProfile.objects.filter(
            user=user,
            assigned_units__course=course,
        ).exists()
    )


@transaction.atomic
def approve_enrollment(application, approved_by, request):
    application = Enrollment.objects.select_for_update().get(pk=application.pk)
    if application.status == Enrollment.Status.REJECTED:
        raise ValidationError("A rejected application cannot be approved.")
    if application.status != Enrollment.Status.PENDING:
        raise ValidationError("Only pending applications can be approved.")

    course = application.course or Course.objects.filter(
        name=application.course_name, active=True
    ).first()
    if course is None or not course.active:
        raise ValidationError("The application does not refer to an active course.")

    if not _can_review_course(approved_by, course):
        raise ValidationError("You are not assigned to teach this course.")

    User = get_user_model()
    matched_users = list(User.objects.filter(email__iexact=application.email)[:2])
    if len(matched_users) > 1:
        raise ValidationError("More than one account uses this email address.")

    is_new_account = not matched_users
    if is_new_account:
        first_name, _, last_name = application.student_name.strip().partition(" ")
        user = User.objects.create_user(
            username=f"applicant-{timezone.now().strftime('%Y%m%d%H%M%S%f')}",
            email=application.email,
            first_name=first_name,
            last_name=last_name,
            is_active=False,
        )
        registration_number = f"SCH-{timezone.localdate().year}-{user.pk:06d}"
        user.username = registration_number
        user.save(update_fields=("username",))
        student = StudentProfile.objects.create(
            user=user,
            registration_number=registration_number,
            phone=application.phone,
        )
    else:
        user = matched_users[0]
        try:
            student = user.student_profile
        except StudentProfile.DoesNotExist as exc:
            raise ValidationError(
                "This email belongs to an account that is not a student."
            ) from exc

    active_year = AcademicYear.objects.filter(is_current=True).first()
    enrollment = CourseEnrollment.objects.filter(
        student=student,
        course=course,
        academic_year=active_year,
        status=CourseEnrollment.Status.ACTIVE,
    ).first()
    if enrollment and enrollment.application_id not in (None, application.pk):
        raise ValidationError("The student is already active in this course for the current year.")
    if enrollment is None:
        enrollment = CourseEnrollment.objects.create(
            student=student,
            course=course,
            application=application,
            academic_year=active_year,
        )
    elif enrollment.application_id is None:
        enrollment.application = application
        enrollment.save(update_fields=("application",))

    application.course = course
    application.status = Enrollment.Status.APPROVED
    application.reviewed_by = approved_by
    application.reviewed_at = timezone.now()
    application.save(update_fields=("course", "status", "reviewed_by", "reviewed_at"))

    login_url = request.build_absolute_uri(reverse("student-login"))
    if is_new_account or not user.is_active:
        activation_url = request.build_absolute_uri(reverse(
            "activate-student",
            kwargs={
                "uidb64": urlsafe_base64_encode(force_bytes(user.pk)),
                "token": default_token_generator.make_token(user),
            },
        ))
        transaction.on_commit(lambda: send_mail(
            subject="Activate your SCHOLAR-MIS student account",
            message=(
                f"Hello {application.student_name},\n\n"
                f"Your application has been approved. Your registration number is "
                f"{student.registration_number}, which is also your portal username.\n\n"
                f"Student Portal: {login_url}\n"
                "Set your password and activate your account using this secure link:\n"
                f"{activation_url}\n\n"
                "If you did not expect this message, please contact the academic office."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        ))
    else:
        transaction.on_commit(lambda: send_mail(
            subject="Your SCHOLAR-MIS course application is approved",
            message=(
                f"Hello {application.student_name},\n\n"
                f"Your application has been approved. Your portal username is {user.username}.\n\n"
                f"Student Portal: {login_url}\n"
                "Sign in using your existing password. If you have forgotten it, use the "
                "password reset link on the sign-in page.\n\n"
                "If you did not expect this message, please contact the academic office."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        ))

    return student


@transaction.atomic
def reject_enrollment(application, rejected_by):
    application = Enrollment.objects.select_for_update().get(pk=application.pk)
    if application.status != Enrollment.Status.PENDING:
        raise ValidationError("Only pending applications can be rejected.")

    course = application.course or Course.objects.filter(
        name=application.course_name
    ).first()
    if course is None or not _can_review_course(rejected_by, course):
        raise ValidationError("You are not assigned to teach this course.")

    application.status = Enrollment.Status.REJECTED
    application.reviewed_by = rejected_by
    application.reviewed_at = timezone.now()
    application.save(update_fields=("status", "reviewed_by", "reviewed_at"))
    return application
