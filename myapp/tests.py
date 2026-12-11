import re
import tempfile
from datetime import date
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils.http import urlsafe_base64_decode
from django.utils.encoding import force_str

from .models import (
    AcademicYear,
    Course,
    CourseEnrollment,
    ContactMessage,
    Enrollment,
    ExaminationResult,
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


User = get_user_model()


class EnrollmentTests(TestCase):
    def setUp(self):
        self.course = Course.objects.get(name="Introduction to Human Anatomy")

    def test_existing_pages_and_portal_entry_pages_render(self):
        page_names = (
            "index",
            "about",
            "contact",
            "courses",
            "course-details",
            "events",
            "starter-page",
            "student-login",
            "instructor-login",
            "password-reset",
        )
        for page_name in page_names:
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)
                if page_name not in ("student-login", "instructor-login", "password-reset"):
                    self.assertContains(response, "Student Portal")

    def test_removed_trainers_routes_return_not_found(self):
        for path in ("/trainers/", "/trainers.html"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_removed_pricing_routes_return_not_found(self):
        for path in ("/pricing/", "/pricing.html"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_contact_page_map_and_address_show_nairobi_kenya(self):
        response = self.client.get(reverse("contact"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Nairobi, Kenya")
        self.assertContains(response, 'title="Map of Nairobi, Kenya"', html=False)
        self.assertContains(
            response,
            "https://www.google.com/maps?q=Nairobi%2C%20Kenya&amp;output=embed",
            html=False,
        )

    def test_events_login_help_popup_opens_from_navigation_link(self):
        response = self.client.get(reverse("events"), {
            "show_portal_login_help": "1",
        })

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Student Portal login help")
        self.assertContains(response, 'data-open="true"', html=False)
        self.assertContains(response, "registration number (username)")
        self.assertContains(response, reverse("student-login"))
        self.assertContains(response, reverse("password-reset"))

    def test_contact_message_is_saved_and_visible_to_django_admin(self):
        response = self.client.post(reverse("contact"), {
            "name": "Amina Otieno",
            "email": "amina@example.com",
            "subject": "Course inquiry",
            "message": "Please send me information about the anatomy course.",
        })

        self.assertRedirects(response, reverse("contact"))
        contact_message = ContactMessage.objects.get()
        self.assertEqual(contact_message.name, "Amina Otieno")
        self.assertEqual(contact_message.email, "amina@example.com")
        self.assertEqual(contact_message.subject, "Course inquiry")
        self.assertFalse(contact_message.is_read)

        admin_user = User.objects.create_superuser(
            username="contact-admin",
            email="admin@example.com",
            password="Admin!Pass2026",
        )
        self.client.login(username=admin_user.username, password="Admin!Pass2026")
        response = self.client.get(reverse("admin:myapp_contactmessage_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Course inquiry")
        self.assertContains(response, "Amina Otieno")

    def test_invalid_contact_message_is_not_saved(self):
        response = self.client.post(reverse("contact"), {
            "name": "Amina Otieno",
            "email": "not-an-email",
            "subject": "Course inquiry",
            "message": "Please contact me.",
        })

        self.assertEqual(response.status_code, 400)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, "Enter a valid email address.", status_code=400)

    def test_course_catalog_renders_active_database_courses_and_details(self):
        self.course.modules = ["Custom anatomy module"]
        self.course.price_label = "Free"
        self.course.save(update_fields=("modules", "price_label"))
        inactive_course = Course.objects.get(name="First Aid and Community Health")
        inactive_course.active = False
        inactive_course.save(update_fields=("active",))

        response = self.client.get(reverse("courses"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Custom anatomy module")
        self.assertContains(response, "Free")
        self.assertNotContains(response, inactive_course.name)
        self.assertEqual(
            response.content.decode().count('class="course-item w-100"'),
            Course.objects.filter(active=True).count(),
        )

    def test_application_is_pending_and_does_not_create_an_account(self):
        response = self.client.post(reverse("enroll"), {
            "student_name": "Amina Otieno",
            "email": "amina@example.com",
            "phone": "",
            "course_name": self.course.name,
        }, follow=True)

        self.assertEqual(response.status_code, 200)
        application = Enrollment.objects.get()
        self.assertEqual(application.status, Enrollment.Status.PENDING)
        self.assertEqual(application.course, self.course)
        self.assertFalse(User.objects.filter(email="amina@example.com").exists())
        self.assertContains(response, "awaiting instructor review")

    def test_invalid_email_or_unknown_course_is_rejected(self):
        response = self.client.post(reverse("enroll"), {
            "student_name": "Amina Otieno",
            "email": "not-an-email",
            "phone": "",
            "course_name": self.course.name,
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Enrollment.objects.count(), 0)

        response = self.client.post(reverse("enroll"), {
            "student_name": "Amina Otieno",
            "email": "amina@example.com",
            "phone": "",
            "course_name": "Unlisted Course",
        })
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Enrollment.objects.count(), 0)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_approval_creates_inactive_student_and_secure_activation_link(self):
        application = Enrollment.objects.create(
            student_name="Amina Otieno",
            email="amina@example.com",
            course_name=self.course.name,
            course=self.course,
        )
        admissions_officer = User.objects.create_superuser(
            username="admissions", email="admissions@example.com", password="Admin!Pass2026"
        )
        request = RequestFactory().get("/", HTTP_HOST="localhost")

        with self.captureOnCommitCallbacks(execute=True):
            profile = approve_enrollment(application, admissions_officer, request)

        user = profile.user
        application.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertEqual(user.username, profile.registration_number)
        self.assertEqual(application.status, Enrollment.Status.APPROVED)
        self.assertEqual(CourseEnrollment.objects.filter(student=profile, course=self.course).count(), 1)
        self.assertEqual(len(mail.outbox), 1)

        activation_path = re.search(r"/portal/activate/([^/]+)/([^/\s]+)", mail.outbox[0].body)
        self.assertIsNotNone(activation_path)
        uidb64, token = activation_path.groups()
        self.assertEqual(force_str(urlsafe_base64_decode(uidb64)), str(user.pk))
        activation_url = reverse("activate-student", kwargs={"uidb64": uidb64, "token": token})
        response = self.client.post(activation_url, {
            "new_password1": "Strong!StudentPass2026",
            "new_password2": "Strong!StudentPass2026",
        })
        self.assertRedirects(response, reverse("student-login"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertTrue(user.check_password("Strong!StudentPass2026"))
        self.assertEqual(len(mail.outbox), 2)


class StudentPortalTests(TestCase):
    def setUp(self):
        self.course = Course.objects.get(name="Introduction to Human Anatomy")
        self.year = AcademicYear.objects.create(
            name="2026-2027",
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 8, 31),
            is_current=True,
        )
        self.semester = Semester.objects.create(
            academic_year=self.year,
            number=1,
            name="Semester 1",
            starts_on=date(2026, 9, 1),
            ends_on=date(2027, 1, 31),
            is_current=True,
        )
        self.student_user = User.objects.create_user(
            username="SCH-2026-000001",
            email="student@example.com",
            password="Strong!StudentPass2026",
            first_name="Amina",
            last_name="Otieno",
            is_active=True,
        )
        self.student = StudentProfile.objects.create(
            user=self.student_user,
            registration_number=self.student_user.username,
            phone="+254700000000",
        )
        self.enrollment = CourseEnrollment.objects.create(
            student=self.student,
            course=self.course,
            academic_year=self.year,
        )
        self.unit = Unit.objects.create(
            course=self.course,
            code="ANAT101",
            name="Human Anatomy I",
            semester_number=1,
        )
        StudentUnitEnrollment.objects.create(
            student=self.student, unit=self.unit, semester=self.semester
        )

    def test_dashboard_renders_when_student_has_no_course_enrollment(self):
        user = User.objects.create_user(
            username="new-student",
            email="new-student@example.com",
            password="Strong!StudentPass2026",
            is_active=True,
        )
        StudentProfile.objects.create(user=user, registration_number="SCH-NEW-0001")
        self.client.login(username=user.username, password="Strong!StudentPass2026")

        response = self.client.get(reverse("student-dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No active course enrollment is assigned")
        self.assertContains(response, "Not assigned")

    def test_dashboard_uses_only_verified_fees_and_own_academic_records(self):
        fee_structure = FeeStructure.objects.create(
            course=self.course, academic_year=self.year, required_amount=50000
        )
        FeePayment.objects.create(
            student=self.student,
            fee_structure=fee_structure,
            amount=30000,
            reference="VERIFIED-001",
            paid_on=date(2026, 10, 1),
            verified=True,
        )
        FeePayment.objects.create(
            student=self.student,
            fee_structure=fee_structure,
            amount=10000,
            reference="UNVERIFIED-001",
            paid_on=date(2026, 10, 2),
            verified=False,
        )

        response = self.client.get(reverse("student-dashboard"))
        self.assertRedirects(response, f"{reverse('student-login')}?next={reverse('student-dashboard')}")

        self.client.login(username=self.student_user.username, password="Strong!StudentPass2026")
        response = self.client.get(reverse("student-dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["amount_paid"], 30000)
        self.assertEqual(response.context["outstanding_balance"], 20000)
        self.assertEqual(response.context["payment_status"], "Partially paid")
        self.assertContains(response, "ANAT101")
        self.assertNotContains(response, "UNVERIFIED-001")

    def test_fee_statement_contains_only_verified_payments_for_current_student(self):
        fee_structure = FeeStructure.objects.create(
            course=self.course, academic_year=self.year, required_amount=50000
        )
        FeePayment.objects.create(
            student=self.student,
            fee_structure=fee_structure,
            amount=12000,
            reference="REF-PDF",
            paid_on=date(2026, 10, 1),
            verified=True,
        )
        FeePayment.objects.create(
            student=self.student,
            fee_structure=fee_structure,
            amount=9000,
            reference="UNVERIFIED-PDF",
            paid_on=date(2026, 10, 2),
            verified=False,
        )
        self.client.login(username=self.student_user.username, password="Strong!StudentPass2026")
        response = self.client.get(reverse("student-fee-statement"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn('attachment; filename="fee-statement.pdf"', response["Content-Disposition"])
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertIn(b"REF-PDF", response.content)
        self.assertIn(b"KSh 12,000.00", response.content)
        self.assertNotIn(b"UNVERIFIED-PDF", response.content)
        self.assertIn(b"/Subtype /Image", response.content)

    def test_fee_statement_pdf_handles_no_verified_payments(self):
        self.client.login(username=self.student_user.username, password="Strong!StudentPass2026")

        response = self.client.get(reverse("student-fee-statement"))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertIn(b"No verified payments recorded.", response.content)
        self.assertIn(b"KSh 0.00", response.content)

    def test_material_download_is_limited_to_enrolled_students(self):
        instructor_user = User.objects.create_user(
            username="lecturer", email="lecturer@example.com", password="Strong!StaffPass2026"
        )
        instructor = InstructorProfile.objects.create(user=instructor_user, staff_number="STAFF-1")
        instructor.assigned_units.add(self.unit)
        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            material = LearningMaterial.objects.create(
                unit=self.unit,
                semester=self.semester,
                instructor=instructor,
                title="Lecture notes",
                file=SimpleUploadedFile("notes.pdf", b"%PDF-1.4 lecture notes"),
                published=True,
            )
            self.client.login(username=self.student_user.username, password="Strong!StudentPass2026")
            response = self.client.get(
                reverse("student-material-download", kwargs={"material_id": material.pk})
            )
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), b"%PDF-1.4 lecture notes")

            other_user = User.objects.create_user(
                username="other-student", email="other@example.com", password="Strong!StudentPass2026"
            )
            StudentProfile.objects.create(user=other_user, registration_number="SCH-2026-000002")
            self.client.logout()
            self.client.login(username=other_user.username, password="Strong!StudentPass2026")
            response = self.client.get(
                reverse("student-material-download", kwargs={"material_id": material.pk})
            )
            self.assertEqual(response.status_code, 404)


class InstructorPortalTests(TestCase):
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_assigned_instructor_approves_application_and_emails_login_setup(self):
        course = Course.objects.get(name="Introduction to Human Anatomy")
        unit = Unit.objects.create(
            course=course, code="ANAT-APP-101", name="Applicant Anatomy", semester_number=1
        )
        instructor_user = User.objects.create_user(
            username="admissions-instructor",
            email="instructor@example.com",
            password="Strong!StaffPass2026",
        )
        instructor = InstructorProfile.objects.create(
            user=instructor_user, staff_number="STAFF-APP-1"
        )
        instructor.assigned_units.add(unit)
        application = Enrollment.objects.create(
            student_name="Amina Otieno",
            email="amina.applicant@example.com",
            course_name=course.name,
            course=course,
        )
        self.client.login(username=instructor_user.username, password="Strong!StaffPass2026")

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(reverse("instructor-dashboard"), {
                "action": "application_approve",
                "application_id": application.pk,
            })

        self.assertRedirects(response, reverse("instructor-dashboard"))
        application.refresh_from_db()
        self.assertEqual(application.status, Enrollment.Status.APPROVED)
        self.assertEqual(application.reviewed_by, instructor_user)
        student = StudentProfile.objects.get(user__email=application.email)
        self.assertFalse(student.user.is_active)
        self.assertFalse(student.user.has_usable_password())
        self.assertTrue(CourseEnrollment.objects.filter(
            student=student, course=course, application=application
        ).exists())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(student.registration_number, mail.outbox[0].body)
        self.assertIn(reverse("student-login"), mail.outbox[0].body)
        self.assertIn("/portal/activate/", mail.outbox[0].body)

    def test_instructor_can_only_review_applications_for_assigned_courses(self):
        course = Course.objects.get(name="Introduction to Human Anatomy")
        other_course = Course.objects.get(name="Paralegal Studies")
        unit = Unit.objects.create(
            course=course, code="ANAT-APP-102", name="Assigned Anatomy", semester_number=1
        )
        instructor_user = User.objects.create_user(
            username="limited-instructor",
            email="limited@example.com",
            password="Strong!StaffPass2026",
        )
        instructor = InstructorProfile.objects.create(
            user=instructor_user, staff_number="STAFF-APP-2"
        )
        instructor.assigned_units.add(unit)
        assigned_application = Enrollment.objects.create(
            student_name="Assigned Applicant",
            email="assigned@example.com",
            course_name=course.name,
            course=course,
        )
        unassigned_application = Enrollment.objects.create(
            student_name="Unassigned Applicant",
            email="unassigned@example.com",
            course_name=other_course.name,
            course=other_course,
        )
        self.client.login(username=instructor_user.username, password="Strong!StaffPass2026")

        response = self.client.get(reverse("instructor-dashboard"))
        self.assertContains(response, "Assigned Applicant")
        self.assertNotContains(response, "Unassigned Applicant")

        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "application_approve",
            "application_id": unassigned_application.pk,
        })
        self.assertEqual(response.status_code, 404)
        unassigned_application.refresh_from_db()
        self.assertEqual(unassigned_application.status, Enrollment.Status.PENDING)

        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "application_reject",
            "application_id": assigned_application.pk,
        })
        self.assertRedirects(response, reverse("instructor-dashboard"))
        assigned_application.refresh_from_db()
        self.assertEqual(assigned_application.status, Enrollment.Status.REJECTED)
        self.assertEqual(assigned_application.reviewed_by, instructor_user)

    def test_instructor_edits_assigned_student_profile_and_student_sees_changes(self):
        course = Course.objects.get(name="Introduction to Human Anatomy")
        year = AcademicYear.objects.create(
            name="2028-2029 Profile Edit",
            starts_on=date(2028, 9, 1),
            ends_on=date(2029, 8, 31),
        )
        semester = Semester.objects.create(
            academic_year=year,
            number=1,
            name="Semester 1",
            starts_on=date(2028, 9, 1),
            ends_on=date(2029, 1, 31),
        )
        unit = Unit.objects.create(
            course=course, code="ANAT301", name="Clinical Anatomy", semester_number=1
        )
        student_user = User.objects.create_user(
            username="profile-student",
            email="old@example.com",
            password="Strong!StudentPass2026",
            first_name="Old",
            last_name="Name",
        )
        student = StudentProfile.objects.create(
            user=student_user, registration_number="SCH-PROFILE-001"
        )
        CourseEnrollment.objects.create(student=student, course=course, academic_year=year)
        StudentUnitEnrollment.objects.create(student=student, unit=unit, semester=semester)
        instructor_user = User.objects.create_user(
            username="profile-instructor",
            email="instructor@example.com",
            password="Strong!StaffPass2026",
        )
        instructor = InstructorProfile.objects.create(
            user=instructor_user, staff_number="STAFF-PROFILE-1"
        )
        instructor.assigned_units.add(unit)
        self.client.login(username=instructor_user.username, password="Strong!StaffPass2026")

        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "student_profile",
            "student_id": student.pk,
            "first_name": "Updated",
            "last_name": "Student",
            "email": "updated@example.com",
            "phone": "+254700111222",
        })

        self.assertRedirects(response, reverse("instructor-dashboard"))
        student_user.refresh_from_db()
        student.refresh_from_db()
        self.assertEqual(student_user.get_full_name(), "Updated Student")
        self.assertEqual(student_user.email, "updated@example.com")
        self.assertEqual(student.phone, "+254700111222")

        unassigned_user = User.objects.create_user(
            username="unassigned-student",
            email="unassigned@example.com",
            password="Strong!StudentPass2026",
        )
        unassigned_student = StudentProfile.objects.create(
            user=unassigned_user, registration_number="SCH-PROFILE-002"
        )
        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "student_profile",
            "student_id": unassigned_student.pk,
            "first_name": "Unauthorized",
            "last_name": "Update",
            "email": "unassigned@example.com",
            "phone": "",
        })
        self.assertEqual(response.status_code, 404)
        unassigned_user.refresh_from_db()
        self.assertEqual(unassigned_user.first_name, "")

        self.client.logout()
        self.client.login(username=student_user.username, password="Strong!StudentPass2026")
        response = self.client.get(reverse("student-dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Updated Student")
        self.assertContains(response, "updated@example.com")
        self.assertContains(response, "+254700111222")

    def test_instructor_edits_and_publishes_result_to_enrolled_student(self):
        course = Course.objects.get(name="Introduction to Human Anatomy")
        year = AcademicYear.objects.create(
            name="2029-2030 Result Edit",
            starts_on=date(2029, 9, 1),
            ends_on=date(2030, 8, 31),
            is_current=True,
        )
        semester = Semester.objects.create(
            academic_year=year,
            number=1,
            name="Semester 1",
            starts_on=date(2029, 9, 1),
            ends_on=date(2030, 1, 31),
            is_current=True,
        )
        unit = Unit.objects.create(
            course=course, code="ANAT401", name="Advanced Anatomy", semester_number=1
        )
        student_user = User.objects.create_user(
            username="result-student",
            email="result-student@example.com",
            password="Strong!StudentPass2026",
        )
        student = StudentProfile.objects.create(
            user=student_user, registration_number="SCH-RESULT-001"
        )
        CourseEnrollment.objects.create(student=student, course=course, academic_year=year)
        StudentUnitEnrollment.objects.create(student=student, unit=unit, semester=semester)
        instructor_user = User.objects.create_user(
            username="result-instructor",
            email="result-instructor@example.com",
            password="Strong!StaffPass2026",
        )
        instructor = InstructorProfile.objects.create(
            user=instructor_user, staff_number="STAFF-RESULT-1"
        )
        instructor.assigned_units.add(unit)
        instructor_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="myapp",
                codename="publish_examinationresult",
            )
        )
        result = ExaminationResult.objects.create(
            student=student,
            unit=unit,
            semester=semester,
            assessment_type=ExaminationResult.AssessmentType.CAT,
            marks=10,
            total_marks=20,
            uploaded_by=instructor,
        )
        self.client.login(username=instructor_user.username, password="Strong!StaffPass2026")

        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "result_edit",
            "result_id": result.pk,
            "marks": "17",
            "total_marks": "20",
            "remarks": "Updated CAT result",
            "publish_result": "on",
        })

        self.assertRedirects(response, reverse("instructor-dashboard"))
        result.refresh_from_db()
        self.assertEqual(result.marks, 17)
        self.assertTrue(result.published)
        response = self.client.post(reverse("instructor-dashboard"), {
            "action": "result_edit",
            "result_id": result.pk,
            "marks": "21",
            "total_marks": "20",
            "remarks": "Invalid marks",
            "publish_result": "on",
        })
        self.assertEqual(response.status_code, 400)
        result.refresh_from_db()
        self.assertEqual(result.marks, 17)
        self.client.logout()
        self.client.login(username=student_user.username, password="Strong!StudentPass2026")
        response = self.client.get(reverse("student-dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "17.00 / 20.00")
        self.assertContains(response, "Updated CAT result")

    def test_instructor_can_only_upload_materials_for_assigned_units(self):
        course = Course.objects.get(name="Introduction to Human Anatomy")
        other_course = Course.objects.get(name="Paralegal Studies")
        year = AcademicYear.objects.create(
            name="2027-2028",
            starts_on=date(2027, 9, 1),
            ends_on=date(2028, 8, 31),
        )
        semester = Semester.objects.create(
            academic_year=year,
            number=1,
            name="Semester 1",
            starts_on=date(2027, 9, 1),
            ends_on=date(2028, 1, 31),
        )
        assigned_unit = Unit.objects.create(
            course=course, code="ANAT201", name="Applied Anatomy", semester_number=1
        )
        unassigned_unit = Unit.objects.create(
            course=other_course, code="LAW201", name="Legal Research", semester_number=1
        )
        user = User.objects.create_user(
            username="lecturer", email="lecturer@example.com", password="Strong!StaffPass2026"
        )
        instructor = InstructorProfile.objects.create(user=user, staff_number="STAFF-2")
        instructor.assigned_units.add(assigned_unit)
        self.client.login(username="lecturer", password="Strong!StaffPass2026")

        with tempfile.TemporaryDirectory() as media_root, override_settings(MEDIA_ROOT=media_root):
            response = self.client.post(reverse("instructor-dashboard"), {
                "action": "material",
                "unit": assigned_unit.pk,
                "semester": semester.pk,
                "title": "Lecture notes",
                "description": "First lecture",
                "file": SimpleUploadedFile("notes.pdf", b"%PDF-1.4 lecture notes"),
            })
            self.assertRedirects(response, reverse("instructor-dashboard"))
            self.assertTrue(LearningMaterial.objects.filter(unit=assigned_unit, instructor=instructor).exists())

            response = self.client.post(reverse("instructor-dashboard"), {
                "action": "material",
                "unit": unassigned_unit.pk,
                "semester": semester.pk,
                "title": "Unauthorized upload",
                "description": "",
                "file": SimpleUploadedFile("notes.pdf", b"%PDF-1.4 lecture notes"),
            })
            self.assertEqual(response.status_code, 400)
            self.assertFalse(LearningMaterial.objects.filter(title="Unauthorized upload").exists())
