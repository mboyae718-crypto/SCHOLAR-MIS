from django.contrib import admin, messages
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import (
    AcademicYear,
    Course,
    CourseEnrollment,
    ContactMessage,
    Department,
    Enrollment,
    Examination,
    ExaminationResult,
    ExaminationTimetable,
    FeePayment,
    FeeStructure,
    InstructorProfile,
    LearningMaterial,
    Semester,
    StudentProfile,
    StudentUnitEnrollment,
    Unit,
)
from .services import approve_enrollment


@admin.action(description="Approve selected applications and create student accounts")
def approve_applications(modeladmin, request, queryset):
    approved = 0
    for application in queryset:
        try:
            approve_enrollment(application, request.user, request)
        except ValidationError as error:
            modeladmin.message_user(
                request,
                f"{application.student_name}: {'; '.join(error.messages)}",
                level=messages.ERROR,
            )
        else:
            approved += 1
    if approved:
        modeladmin.message_user(
            request,
            f"Approved {approved} application(s). Student portal login or activation details were emailed.",
            level=messages.SUCCESS,
        )


@admin.action(description="Reject selected pending applications")
def reject_applications(modeladmin, request, queryset):
    updated = queryset.filter(status=Enrollment.Status.PENDING).update(
        status=Enrollment.Status.REJECTED,
        reviewed_by=request.user,
        reviewed_at=timezone.now(),
    )
    modeladmin.message_user(request, f"Rejected {updated} pending application(s).")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student_name", "course_name", "email", "status", "submitted_at")
    list_filter = ("status", "submitted_at")
    search_fields = ("student_name", "course_name", "email")
    readonly_fields = ("status", "reviewed_at", "reviewed_by", "submitted_at")
    actions = (approve_applications, reject_applications)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "category", "level", "price_label", "department", "active")
    list_filter = ("category", "level", "active", "department")
    search_fields = ("code", "name", "description")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "submitted_at", "is_read")
    list_filter = ("is_read", "submitted_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("name", "email", "subject", "message", "submitted_at")
    list_editable = ("is_read",)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    search_fields = ("name", "code")
    list_display = ("code", "name")


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ("registration_number", "user", "department", "phone")
    search_fields = ("registration_number", "user__first_name", "user__last_name", "user__email")
    list_filter = ("department",)


@admin.register(InstructorProfile)
class InstructorProfileAdmin(admin.ModelAdmin):
    list_display = ("staff_number", "user", "department")
    search_fields = ("staff_number", "user__first_name", "user__last_name", "user__email")
    list_filter = ("department",)
    filter_horizontal = ("assigned_units",)


@admin.register(CourseEnrollment)
class CourseEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "academic_year", "status", "enrolled_at")
    list_filter = ("status", "academic_year", "course")
    search_fields = ("student__registration_number", "student__user__email", "course__name")


@admin.register(AcademicYear)
class AcademicYearAdmin(admin.ModelAdmin):
    list_display = ("name", "starts_on", "ends_on", "is_current")
    list_filter = ("is_current",)


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("name", "academic_year", "number", "starts_on", "ends_on", "is_current")
    list_filter = ("academic_year", "is_current")


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "course", "semester_number")
    list_filter = ("course", "semester_number")
    search_fields = ("code", "name", "course__name")


@admin.register(StudentUnitEnrollment)
class StudentUnitEnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "unit", "semester", "enrolled_at")
    list_filter = ("semester", "unit__course")
    search_fields = ("student__registration_number", "unit__code", "unit__name")


@admin.register(FeeStructure)
class FeeStructureAdmin(admin.ModelAdmin):
    list_display = ("course", "academic_year", "required_amount", "due_date")
    list_filter = ("academic_year", "course")


@admin.register(FeePayment)
class FeePaymentAdmin(admin.ModelAdmin):
    list_display = ("student", "fee_structure", "amount", "paid_on", "reference", "verified")
    list_filter = ("verified", "paid_on", "fee_structure__academic_year")
    search_fields = ("student__registration_number", "reference")
    readonly_fields = ("recorded_at", "verified_by")

    def save_model(self, request, obj, form, change):
        if obj.verified:
            obj.verified_by = request.user
        else:
            obj.verified_by = None
        super().save_model(request, obj, form, change)


@admin.register(LearningMaterial)
class LearningMaterialAdmin(admin.ModelAdmin):
    list_display = ("title", "unit", "semester", "instructor", "published", "uploaded_at")
    list_filter = ("published", "semester", "unit__course")
    search_fields = ("title", "unit__code", "unit__name")
    readonly_fields = ("uploaded_at",)


@admin.register(Examination)
class ExaminationAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "semester", "published", "posted_at")
    list_filter = ("published", "semester", "course")
    search_fields = ("title", "course__name", "announcement")
    readonly_fields = ("posted_at",)


@admin.register(ExaminationTimetable)
class ExaminationTimetableAdmin(admin.ModelAdmin):
    list_display = ("title", "unit", "semester", "starts_at", "location", "published")
    list_filter = ("published", "semester", "unit__course")
    search_fields = ("title", "unit__code", "unit__name", "location")


@admin.register(ExaminationResult)
class ExaminationResultAdmin(admin.ModelAdmin):
    list_display = ("student", "unit", "semester", "assessment_type", "marks", "total_marks", "published")
    list_filter = ("published", "assessment_type", "semester", "unit__course")
    search_fields = ("student__registration_number", "unit__code", "unit__name")
    readonly_fields = ("uploaded_at",)
