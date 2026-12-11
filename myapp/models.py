from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class Course(models.Model):
    class Level(models.TextChoices):
        CERTIFICATE = "certificate", "Certificate"
        DIPLOMA = "diploma", "Diploma"
        DEGREE = "degree", "Degree"
        OFFER = "offer", "Course on offer"

    class Category(models.TextChoices):
        MEDICINE = "medicine", "Medicine"
        LAW = "law", "Law"
        COMPUTER_SCIENCE = "computer_science", "Computer Science"

    code = models.CharField(max_length=20, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    name = models.CharField(max_length=200, unique=True)
    category = models.CharField(max_length=30, choices=Category.choices)
    level = models.CharField(max_length=20, choices=Level.choices)
    description = models.TextField()
    duration = models.CharField(max_length=80, blank=True)
    price_label = models.CharField(max_length=40, blank=True)
    modules = models.JSONField(default=list, blank=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="courses", null=True, blank=True
    )
    sponsored_by = models.CharField(max_length=120, blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ("level", "name")

    def __str__(self):
        return self.name


class ContactMessage(models.Model):
    name = models.CharField(max_length=100)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    submitted_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ("is_read", "-submitted_at")
        verbose_name = "contact message"
        verbose_name_plural = "contact messages"

    def __str__(self):
        return f"{self.subject} - {self.name}"


class AcademicYear(models.Model):
    name = models.CharField(max_length=30, unique=True)
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ("-starts_on",)

    def clean(self):
        if self.ends_on and self.starts_on and self.ends_on <= self.starts_on:
            raise ValidationError({"ends_on": "The end date must be after the start date."})

    def __str__(self):
        return self.name


class Semester(models.Model):
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="semesters"
    )
    number = models.PositiveSmallIntegerField()
    name = models.CharField(max_length=40)
    starts_on = models.DateField()
    ends_on = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ("academic_year", "number")
        constraints = [
            models.UniqueConstraint(
                fields=("academic_year", "number"), name="unique_semester_per_academic_year"
            )
        ]

    def clean(self):
        if self.ends_on and self.starts_on and self.ends_on <= self.starts_on:
            raise ValidationError({"ends_on": "The end date must be after the start date."})

    def __str__(self):
        return f"{self.name} ({self.academic_year})"


class Unit(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="units")
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    semester_number = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("course", "semester_number", "code")

    def __str__(self):
        return f"{self.code} - {self.name}"


class Enrollment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"

    student_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)
    course_name = models.CharField(max_length=200)
    course = models.ForeignKey(
        Course, on_delete=models.PROTECT, related_name="applications", null=True, blank=True
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reviewed_enrollments",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ("-submitted_at",)

    def __str__(self):
        return f"{self.student_name} - {self.course_name} ({self.get_status_display()})"


class StudentProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student_profile"
    )
    registration_number = models.CharField(max_length=32, unique=True)
    phone = models.CharField(max_length=30, blank=True)
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, related_name="students", null=True, blank=True
    )
    profile_photo = models.FileField(
        upload_to="student_profiles/",
        blank=True,
        validators=[FileExtensionValidator(("jpg", "jpeg", "png", "webp"))],
    )

    def __str__(self):
        return self.registration_number


class InstructorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="instructor_profile"
    )
    staff_number = models.CharField(max_length=32, unique=True)
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, related_name="instructors", null=True, blank=True
    )
    assigned_units = models.ManyToManyField(Unit, blank=True, related_name="instructors")

    def __str__(self):
        return self.staff_number


class CourseEnrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        SUSPENDED = "suspended", "Suspended"

    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="course_enrollments"
    )
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="enrollments")
    application = models.OneToOneField(
        Enrollment,
        on_delete=models.SET_NULL,
        related_name="course_enrollment",
        null=True,
        blank=True,
    )
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="course_enrollments", null=True, blank=True
    )
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-enrolled_at",)

    def __str__(self):
        return f"{self.student} - {self.course}"


class StudentUnitEnrollment(models.Model):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="unit_enrollments"
    )
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="student_enrollments")
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, related_name="student_unit_enrollments"
    )
    enrolled_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("semester", "unit")
        constraints = [
            models.UniqueConstraint(
                fields=("student", "unit", "semester"), name="unique_student_unit_semester"
            )
        ]

    def clean(self):
        if self.unit_id and self.semester_id and self.unit.semester_number != self.semester.number:
            raise ValidationError("The unit does not belong to this semester.")
        if self.student_id and self.unit_id and not CourseEnrollment.objects.filter(
            student=self.student,
            course_id=self.unit.course_id,
            status=CourseEnrollment.Status.ACTIVE,
        ).exists():
            raise ValidationError("The student must have an active enrollment in this course.")

    def __str__(self):
        return f"{self.student} - {self.unit} ({self.semester})"


class FeeStructure(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="fee_structures")
    academic_year = models.ForeignKey(
        AcademicYear, on_delete=models.PROTECT, related_name="fee_structures"
    )
    required_amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0)]
    )
    due_date = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ("-academic_year__starts_on", "course__name")
        constraints = [
            models.UniqueConstraint(
                fields=("course", "academic_year"), name="unique_course_fee_per_year"
            )
        ]

    def __str__(self):
        return f"{self.course} fees - {self.academic_year}"


class FeePayment(models.Model):
    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="fee_payments"
    )
    fee_structure = models.ForeignKey(
        FeeStructure, on_delete=models.PROTECT, related_name="payments"
    )
    amount = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(0.01)]
    )
    reference = models.CharField(max_length=100, unique=True, null=True, blank=True)
    paid_on = models.DateField()
    verified = models.BooleanField(default=False)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="verified_fee_payments",
        null=True,
        blank=True,
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-paid_on", "-recorded_at")

    def clean(self):
        if self.student_id and self.fee_structure_id and not CourseEnrollment.objects.filter(
            student=self.student,
            course_id=self.fee_structure.course_id,
        ).exists():
            raise ValidationError("The student is not enrolled in the course for this fee.")

    def __str__(self):
        return f"{self.student} - KSh {self.amount}"


class LearningMaterial(models.Model):
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="learning_materials")
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, related_name="learning_materials"
    )
    instructor = models.ForeignKey(
        InstructorProfile, on_delete=models.PROTECT, related_name="learning_materials"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    file = models.FileField(
        upload_to="learning_materials/",
        validators=[FileExtensionValidator(("pdf", "doc", "docx", "ppt", "pptx"))],
    )
    published = models.BooleanField(default=False)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-uploaded_at",)

    def clean(self):
        errors = {}
        if self.unit_id and self.instructor_id:
            if not self.instructor.assigned_units.filter(pk=self.unit_id).exists():
                errors["unit"] = "You can only upload materials for your assigned units."
        if self.unit_id and self.semester_id and self.unit.semester_number != self.semester.number:
            errors["semester"] = "The selected semester does not match this unit."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.title} ({self.unit})"


class Examination(models.Model):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="examinations")
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, related_name="examinations"
    )
    title = models.CharField(max_length=200)
    announcement = models.TextField(blank=True)
    instructions = models.TextField(blank=True)
    published = models.BooleanField(default=False)
    posted_by = models.ForeignKey(
        InstructorProfile,
        on_delete=models.SET_NULL,
        related_name="examinations",
        null=True,
        blank=True,
    )
    posted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("semester", "title")

    def clean(self):
        if self.posted_by_id and self.course_id and self.semester_id:
            if not self.posted_by.assigned_units.filter(
                course_id=self.course_id,
                semester_number=self.semester.number,
            ).exists():
                raise ValidationError("You can only post announcements for your assigned courses.")

    def __str__(self):
        return f"{self.title} - {self.course}"


class ExaminationTimetable(models.Model):
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="timetable_entries")
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, related_name="timetable_entries"
    )
    title = models.CharField(max_length=200)
    starts_at = models.DateTimeField()
    location = models.CharField(max_length=160, blank=True)
    instructions = models.TextField(blank=True)
    published = models.BooleanField(default=False)
    posted_by = models.ForeignKey(
        InstructorProfile,
        on_delete=models.SET_NULL,
        related_name="timetable_entries",
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ("starts_at",)

    def clean(self):
        errors = {}
        if self.unit_id and self.semester_id and self.unit.semester_number != self.semester.number:
            errors["semester"] = "The unit does not belong to this semester."
        if self.posted_by_id and self.unit_id:
            if not self.posted_by.assigned_units.filter(pk=self.unit_id).exists():
                errors["unit"] = "You can only post timetables for your assigned units."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.title} - {self.unit}"


class ExaminationResult(models.Model):
    class AssessmentType(models.TextChoices):
        CAT = "cat", "Continuous Assessment"
        FINAL = "final", "Final examination"

    student = models.ForeignKey(
        StudentProfile, on_delete=models.CASCADE, related_name="examination_results"
    )
    unit = models.ForeignKey(Unit, on_delete=models.CASCADE, related_name="results")
    semester = models.ForeignKey(
        Semester, on_delete=models.PROTECT, related_name="examination_results"
    )
    assessment_type = models.CharField(max_length=10, choices=AssessmentType.choices)
    marks = models.DecimalField(max_digits=7, decimal_places=2, validators=[MinValueValidator(0)])
    total_marks = models.DecimalField(
        max_digits=7, decimal_places=2, validators=[MinValueValidator(0.01)]
    )
    remarks = models.CharField(max_length=240, blank=True)
    published = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        InstructorProfile, on_delete=models.PROTECT, related_name="uploaded_results"
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("semester", "unit", "assessment_type")
        permissions = [
            ("publish_examinationresult", "Can publish examination results"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("student", "unit", "semester", "assessment_type"),
                name="unique_student_assessment_result",
            )
        ]

    def clean(self):
        errors = {}
        if self.marks is not None and self.total_marks is not None and self.marks > self.total_marks:
            errors["marks"] = "Marks cannot exceed the total marks."
        if self.student_id and self.unit_id and self.semester_id:
            if not StudentUnitEnrollment.objects.filter(
                student=self.student, unit=self.unit, semester=self.semester
            ).exists():
                errors["student"] = "The student is not enrolled in this unit and semester."
        if self.unit_id and self.semester_id and self.unit.semester_number != self.semester.number:
            errors["semester"] = "The selected semester does not match this unit."
        if self.uploaded_by_id and self.unit_id:
            if not self.uploaded_by.assigned_units.filter(pk=self.unit_id).exists():
                errors["unit"] = "You can only enter results for your assigned units."
        if errors:
            raise ValidationError(errors)

    @property
    def percentage(self):
        if not self.total_marks:
            return None
        return round(self.marks * 100 / self.total_marks, 2)

    def __str__(self):
        return f"{self.student} - {self.unit} ({self.get_assessment_type_display()})"
