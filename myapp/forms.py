from django import forms
from django.contrib.auth.forms import AuthenticationForm, SetPasswordForm
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import (
    Course,
    ContactMessage,
    Enrollment,
    Examination,
    ExaminationResult,
    ExaminationTimetable,
    InstructorProfile,
    LearningMaterial,
    Semester,
    StudentProfile,
    StudentUnitEnrollment,
    Unit,
)


class ContactMessageForm(forms.ModelForm):
    message = forms.CharField(
        max_length=10000,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 6}),
    )

    class Meta:
        model = ContactMessage
        fields = ("name", "email", "subject", "message")
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
            "subject": forms.TextInput(attrs={"class": "form-control"}),
        }


class EnrollmentForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ("student_name", "email", "phone", "course_name")
        widgets = {
            "student_name": forms.TextInput(attrs={"class": "form-control", "autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "autocomplete": "email"}),
            "phone": forms.TelInput(attrs={"class": "form-control", "autocomplete": "tel"}),
            "course_name": forms.HiddenInput(),
        }

    def clean_course_name(self):
        course_name = self.cleaned_data["course_name"].strip()
        if not Course.objects.filter(name=course_name, active=True).exists():
            raise ValidationError("Select an available course from the course list.")
        return course_name


class PortalLoginForm(AuthenticationForm):
    username = forms.CharField(
        label="Registration number / username",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "autocomplete": "username",
            "autofocus": True,
        }),
    )
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "autocomplete": "current-password",
        }),
    )


class StudentActivationForm(SetPasswordForm):
    pass


class LearningMaterialForm(forms.ModelForm):
    class Meta:
        model = LearningMaterial
        fields = ("unit", "semester", "title", "description", "file", "published")
        widgets = {
            "unit": forms.Select(attrs={"class": "form-select"}),
            "semester": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "file": forms.ClearableFileInput(attrs={"class": "form-control"}),
            "published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, instructor, **kwargs):
        super().__init__(*args, **kwargs)
        self.instructor = instructor
        assigned_units = instructor.assigned_units.all()
        self.fields["unit"].queryset = assigned_units
        semester_numbers = assigned_units.values_list("semester_number", flat=True).distinct()
        self.fields["semester"].queryset = Semester.objects.filter(number__in=semester_numbers)

    def clean_file(self):
        uploaded_file = self.cleaned_data["file"]
        if uploaded_file.size > 20 * 1024 * 1024:
            raise ValidationError("Files must be 20 MB or smaller.")
        return uploaded_file

    def clean(self):
        cleaned_data = super().clean()
        unit = cleaned_data.get("unit")
        semester = cleaned_data.get("semester")
        if unit and semester and unit.semester_number != semester.number:
            self.add_error("semester", "Choose a semester that matches the selected unit.")
        return cleaned_data


class ExaminationTimetableForm(forms.ModelForm):
    class Meta:
        model = ExaminationTimetable
        fields = ("unit", "semester", "title", "starts_at", "location", "instructions", "published")
        widgets = {
            "unit": forms.Select(attrs={"class": "form-select"}),
            "semester": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "starts_at": forms.DateTimeInput(attrs={"class": "form-control", "type": "datetime-local"}),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "instructions": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, instructor, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["unit"].queryset = instructor.assigned_units.all()
        semester_numbers = instructor.assigned_units.values_list("semester_number", flat=True).distinct()
        self.fields["semester"].queryset = Semester.objects.filter(number__in=semester_numbers)

    def clean(self):
        cleaned_data = super().clean()
        unit = cleaned_data.get("unit")
        semester = cleaned_data.get("semester")
        if unit and semester and unit.semester_number != semester.number:
            self.add_error("semester", "Choose a semester that matches the selected unit.")
        return cleaned_data


class ExaminationAnnouncementForm(forms.ModelForm):
    class Meta:
        model = Examination
        fields = ("course", "semester", "title", "announcement", "instructions", "published")
        widgets = {
            "course": forms.Select(attrs={"class": "form-select"}),
            "semester": forms.Select(attrs={"class": "form-select"}),
            "title": forms.TextInput(attrs={"class": "form-control"}),
            "announcement": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "instructions": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "published": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }

    def __init__(self, *args, instructor, **kwargs):
        super().__init__(*args, **kwargs)
        assigned_units = instructor.assigned_units.all()
        self.fields["course"].queryset = Course.objects.filter(
            units__in=assigned_units
        ).distinct()
        semester_numbers = assigned_units.values_list("semester_number", flat=True).distinct()
        self.fields["semester"].queryset = Semester.objects.filter(number__in=semester_numbers)

    def clean(self):
        cleaned_data = super().clean()
        course = cleaned_data.get("course")
        semester = cleaned_data.get("semester")
        if course and semester and not self.fields["course"].queryset.filter(
            pk=course.pk, units__semester_number=semester.number
        ).exists():
            self.add_error("semester", "You are not assigned to a unit in this course and semester.")
        return cleaned_data


class ExaminationResultForm(forms.ModelForm):
    class Meta:
        model = ExaminationResult
        fields = ("student", "unit", "semester", "assessment_type", "marks", "total_marks", "remarks")
        widgets = {
            "student": forms.Select(attrs={"class": "form-select"}),
            "unit": forms.Select(attrs={"class": "form-select"}),
            "semester": forms.Select(attrs={"class": "form-select"}),
            "assessment_type": forms.Select(attrs={"class": "form-select"}),
            "marks": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "total_marks": forms.NumberInput(attrs={"class": "form-control", "min": "0.01", "step": "0.01"}),
            "remarks": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, instructor, **kwargs):
        super().__init__(*args, **kwargs)
        assigned_units = instructor.assigned_units.all()
        self.fields["unit"].queryset = assigned_units
        semester_numbers = assigned_units.values_list("semester_number", flat=True).distinct()
        self.fields["semester"].queryset = Semester.objects.filter(number__in=semester_numbers)
        self.fields["student"].queryset = StudentProfile.objects.filter(
            unit_enrollments__unit__in=assigned_units
        ).distinct()

    def clean(self):
        cleaned_data = super().clean()
        student = cleaned_data.get("student")
        unit = cleaned_data.get("unit")
        semester = cleaned_data.get("semester")
        if student and unit and semester and not StudentUnitEnrollment.objects.filter(
            student=student, unit=unit, semester=semester
        ).exists():
            self.add_error("student", "This student is not enrolled in the selected unit and semester.")
        if unit and semester and unit.semester_number != semester.number:
            self.add_error("semester", "Choose a semester that matches the selected unit.")
        return cleaned_data


class InstructorStudentProfileForm(forms.Form):
    first_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    last_name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": "form-control"}),
    )
    phone = forms.CharField(
        max_length=30,
        required=False,
        widget=forms.TelInput(attrs={"class": "form-control"}),
    )

    def __init__(self, *args, student, **kwargs):
        super().__init__(*args, **kwargs)
        self.student = student
        self.fields["first_name"].initial = student.user.first_name
        self.fields["last_name"].initial = student.user.last_name
        self.fields["email"].initial = student.user.email
        self.fields["phone"].initial = student.phone

    def save(self):
        if not self.is_valid():
            raise ValueError("Cannot save an invalid student profile form.")

        user = self.student.user
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]
        user.email = self.cleaned_data["email"]
        with transaction.atomic():
            user.save(update_fields=("first_name", "last_name", "email"))
            self.student.phone = self.cleaned_data["phone"]
            self.student.save(update_fields=("phone",))
        return self.student


class InstructorExaminationResultEditForm(forms.ModelForm):
    class Meta:
        model = ExaminationResult
        fields = ("marks", "total_marks", "remarks")
        widgets = {
            "marks": forms.NumberInput(attrs={"class": "form-control", "min": "0", "step": "0.01"}),
            "total_marks": forms.NumberInput(attrs={"class": "form-control", "min": "0.01", "step": "0.01"}),
            "remarks": forms.TextInput(attrs={"class": "form-control"}),
        }
