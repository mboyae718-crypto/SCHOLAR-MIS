import io
import mimetypes
import os
from decimal import Decimal
from functools import wraps
from xml.sax.saxutils import escape

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db.models import Exists, OuterRef, Sum
from django.http import FileResponse, Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .forms import (
    ContactMessageForm,
    EnrollmentForm,
    ExaminationAnnouncementForm,
    InstructorExaminationResultEditForm,
    InstructorStudentProfileForm,
    ExaminationResultForm,
    ExaminationTimetableForm,
    LearningMaterialForm,
    PortalLoginForm,
    StudentActivationForm,
)
from .models import (
    Course,
    CourseEnrollment,
    Enrollment,
    Examination,
    ExaminationResult,
    ExaminationTimetable,
    FeePayment,
    FeeStructure,
    InstructorProfile,
    LearningMaterial,
    StudentProfile,
    StudentUnitEnrollment,
)
from .services import approve_enrollment, reject_enrollment


def about(request):
    return render(request, "about.html")


def contact(request):
    form = ContactMessageForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            form.save()
            messages.success(request, "Your message was sent to the academic services team.")
            return redirect("contact")
        return render(request, "contact.html", {"contact_form": form}, status=400)
    return render(request, "contact.html", {"contact_form": form})


def course_details(request):
    return render(request, "course-details.html")


def _course_page_sections():
    course_sections = (
        {
            "level": Course.Level.CERTIFICATE,
            "title": "Certificate Courses",
            "description": "Short courses to build practical foundations.",
        },
        {
            "level": Course.Level.DIPLOMA,
            "title": "Diploma Courses",
            "description": "Advanced applied courses, priced from $90 to $120.",
        },
        {
            "level": Course.Level.DEGREE,
            "title": "Degree Courses",
            "description": "In-depth, advanced study in specialist disciplines.",
        },
        {
            "level": Course.Level.OFFER,
            "title": "Courses on Offer",
            "description": "Sponsored learning opportunities.",
        },
    )
    for section in course_sections:
        section["courses"] = Course.objects.filter(
            level=section["level"], active=True
        ).select_related("department").order_by("code")
    return course_sections


def course(request):
    return render(request, "courses.html", {
        "enrollment_form": EnrollmentForm(),
        "open_enrollment_modal": False,
        "course_sections": _course_page_sections(),
    })


def enroll(request):
    if request.method != "POST":
        return redirect("courses")

    form = EnrollmentForm(request.POST)
    if form.is_valid():
        application = form.save(commit=False)
        application.course = Course.objects.get(name=application.course_name, active=True)
        application.save()
        messages.success(
            request,
            "Your application has been received and is awaiting instructor review.",
        )
        return redirect("courses")

    return render(request, "courses.html", {
        "enrollment_form": form,
        "open_enrollment_modal": True,
        "course_sections": _course_page_sections(),
    }, status=400)


def events(request):
    return render(request, "events.html", {
        "show_portal_login_help": request.GET.get("show_portal_login_help") == "1",
    })


def index(request):
    return render(request, "index.html")


def starter_page(request):
    return render(request, "starter-page.html")





def student_login(request):
    form = PortalLoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if not StudentProfile.objects.filter(user=user).exists():
            form.add_error(None, "This account does not have student portal access.")
        else:
            login(request, user)
            request.session.set_expiry(60 * 60 * 24 * 30 if request.POST.get("remember_me") else 0)
            return redirect("student-dashboard")
    return render(request, "portal/login.html", {"form": form, "portal_role": "student"})


def instructor_login(request):
    form = PortalLoginForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        if not InstructorProfile.objects.filter(user=user).exists():
            form.add_error(None, "This account does not have instructor portal access.")
        else:
            login(request, user)
            request.session.set_expiry(60 * 60 * 24 * 30 if request.POST.get("remember_me") else 0)
            return redirect("instructor-dashboard")
    return render(request, "portal/login.html", {"form": form, "portal_role": "instructor"})


def activate_student(request, uidb64, token):
    User = get_user_model()
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User._default_manager.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is None or user.is_active or not default_token_generator.check_token(user, token):
        return render(request, "portal/activation_invalid.html", status=400)

    form = StudentActivationForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        user.is_active = True
        user.save(update_fields=("password", "is_active"))
        send_mail(
            "Your SCHOLAR-MIS account is active",
            "Your student account has been activated. You can now sign in to the Student Portal.",
            None,
            [user.email],
            fail_silently=False,
        )
        messages.success(request, "Your account is active. Please sign in.")
        return redirect("student-login")

    return render(request, "portal/activate_student.html", {"form": form})


def portal_logout(request):
    if request.method == "POST":
        logout(request)
    return redirect("index")


def role_required(profile_model, login_name):
    def decorator(view_func):
        @login_required(login_url=login_name)
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not profile_model.objects.filter(user=request.user).exists():
                return HttpResponseForbidden("This account is not authorized to access this portal.")
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator


student_required = role_required(StudentProfile, "student-login")
instructor_required = role_required(InstructorProfile, "instructor-login")


@student_required
def student_dashboard(request):
    student = StudentProfile.objects.select_related("user", "department").get(user=request.user)
    enrollments = CourseEnrollment.objects.filter(
        student=student,
        status=CourseEnrollment.Status.ACTIVE,
    ).select_related("course", "course__department", "academic_year")
    current_enrollment = enrollments.first()
    fee_structure = None
    required_fee = None
    amount_paid = 0
    outstanding_balance = None
    payment_status = "Not configured"
    payments = FeePayment.objects.none()

    if current_enrollment:
        fee_structure = FeeStructure.objects.filter(
            course=current_enrollment.course,
            academic_year__is_current=True,
        ).select_related("academic_year").first()
        if fee_structure:
            payments = FeePayment.objects.filter(
                student=student,
                fee_structure=fee_structure,
                verified=True,
            )
            required_fee = fee_structure.required_amount
            amount_paid = payments.aggregate(total=Sum("amount"))["total"] or 0
            outstanding_balance = max(required_fee - amount_paid, 0)
            if outstanding_balance == 0:
                payment_status = "Fully paid"
            elif amount_paid:
                payment_status = "Partially paid"
            else:
                payment_status = "Unpaid"

    unit_enrollment = StudentUnitEnrollment.objects.filter(student=student)
    current_unit_enrollment = unit_enrollment.select_related(
        "semester__academic_year"
    ).filter(semester__is_current=True).first() or unit_enrollment.select_related(
        "semester__academic_year"
    ).first()
    enrolled_pair = StudentUnitEnrollment.objects.filter(
        student=student,
        unit_id=OuterRef("unit_id"),
        semester_id=OuterRef("semester_id"),
    )
    materials = LearningMaterial.objects.filter(published=True).annotate(
        student_enrolled=Exists(enrolled_pair)
    ).filter(student_enrolled=True).select_related(
        "unit__course", "semester__academic_year", "instructor__user"
    )
    timetables = ExaminationTimetable.objects.filter(published=True).annotate(
        student_enrolled=Exists(enrolled_pair)
    ).filter(student_enrolled=True).select_related("unit", "semester")
    exams = Examination.objects.filter(
        published=True,
        course__enrollments__student=student,
        course__enrollments__status=CourseEnrollment.Status.ACTIVE,
    ).select_related("course", "semester").distinct()
    results = ExaminationResult.objects.filter(
        student=student, published=True
    ).select_related("unit", "semester").distinct()

    return render(request, "portal/student_dashboard.html", {
        "student": student,
        "enrollments": enrollments,
        "current_enrollment": current_enrollment,
        "current_unit_enrollment": current_unit_enrollment,
        "unit_enrollments": unit_enrollment.select_related(
            "unit__course", "semester__academic_year"
        ),
        "fee_structure": fee_structure,
        "required_fee": required_fee,
        "amount_paid": amount_paid,
        "outstanding_balance": outstanding_balance,
        "payment_status": payment_status,
        "payments": payments.select_related("fee_structure"),
        "materials": materials,
        "timetables": timetables,
        "examinations": exams,
        "results": results,
    })


@student_required
def student_profile_photo(request):
    student = StudentProfile.objects.get(user=request.user)
    if not student.profile_photo:
        raise Http404("No profile photo is available.")
    content_type = mimetypes.guess_type(student.profile_photo.name)[0] or "application/octet-stream"
    return FileResponse(
        student.profile_photo.open("rb"),
        content_type=content_type,
        filename=os.path.basename(student.profile_photo.name),
    )


@student_required
def student_fee_statement(request):
    student = StudentProfile.objects.get(user=request.user)
    payments = list(FeePayment.objects.filter(
        student=student, verified=True
    ).select_related("fee_structure__course", "fee_structure__academic_year"))
    total_paid = sum((payment.amount for payment in payments), Decimal("0.00"))

    green = colors.HexColor("#176247")
    dark_green = colors.HexColor("#104a36")
    gold = colors.HexColor("#e5b73b")
    pale_gold = colors.HexColor("#fff5d6")
    ink = colors.HexColor("#20302a")
    muted = colors.HexColor("#687871")
    page_width, page_height = A4
    buffer = io.BytesIO()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "FeeStatementTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        textColor=dark_green,
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "FeeStatementBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=ink,
    )
    small_style = ParagraphStyle(
        "FeeStatementSmall",
        parent=body_style,
        fontSize=8,
        leading=10,
        textColor=muted,
    )
    label_style = ParagraphStyle(
        "FeeStatementLabel",
        parent=body_style,
        fontName="Helvetica-Bold",
        textColor=green,
    )
    table_header_style = ParagraphStyle(
        "FeeStatementTableHeader",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
    )
    amount_style = ParagraphStyle(
        "FeeStatementAmount",
        parent=small_style,
        alignment=TA_RIGHT,
    )
    total_style = ParagraphStyle(
        "FeeStatementTotal",
        parent=body_style,
        fontName="Helvetica-Bold",
        fontSize=12,
        alignment=TA_RIGHT,
        textColor=dark_green,
    )
    story = [
        Paragraph("Student Fee Statement", title_style),
        Paragraph("Verified payments recorded for your SCHOLAR-MIS account.", body_style),
        Spacer(1, 7 * mm),
    ]

    full_name = student.user.get_full_name() or student.user.username
    student_details = Table(
        [
            [Paragraph("STUDENT", label_style), Paragraph(escape(full_name), body_style)],
            [Paragraph("REGISTRATION NUMBER", label_style),
             Paragraph(escape(student.registration_number), body_style)],
            [Paragraph("STATEMENT DATE", label_style),
             Paragraph(timezone.localdate().strftime("%d %B %Y"), body_style)],
        ],
        colWidths=(48 * mm, 126 * mm),
        hAlign="LEFT",
    )
    student_details.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f3f7f4")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#e2eae5")),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#e2eae5")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend((student_details, Spacer(1, 8 * mm)))

    payment_rows = [[
        Paragraph("DATE PAID", table_header_style),
        Paragraph("COURSE", table_header_style),
        Paragraph("ACADEMIC YEAR", table_header_style),
        Paragraph("REFERENCE", table_header_style),
        Paragraph("AMOUNT (KSh)", table_header_style),
    ]]
    for payment in payments:
        payment_rows.append([
            Paragraph(payment.paid_on.strftime("%d %b %Y"), small_style),
            Paragraph(escape(payment.fee_structure.course.name), small_style),
            Paragraph(escape(payment.fee_structure.academic_year.name), small_style),
            Paragraph(escape(payment.reference or "N/A"), small_style),
            Paragraph(f"{payment.amount:,.2f}", amount_style),
        ])
    if not payments:
        payment_rows.append([
            Paragraph("No verified payments recorded.", small_style),
            "",
            "",
            "",
            "",
        ])

    payment_table = Table(
        payment_rows,
        colWidths=(25 * mm, 52 * mm, 36 * mm, 31 * mm, 30 * mm),
        repeatRows=1,
        hAlign="LEFT",
    )
    payment_table_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), green),
        ("LINEBELOW", (0, 0), (-1, 0), 2, gold),
        ("GRID", (0, 1), (-1, -1), 0.4, colors.HexColor("#e2eae5")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         (colors.white, colors.HexColor("#f7faf8"))),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]
    if not payments:
        payment_table_styles.append(("SPAN", (0, 1), (-1, 1)))
    payment_table.setStyle(TableStyle(payment_table_styles))
    story.extend((payment_table, Spacer(1, 7 * mm)))

    total_table = Table(
        [[
            Paragraph("TOTAL VERIFIED PAYMENTS", label_style),
            Paragraph(f"KSh {total_paid:,.2f}", total_style),
        ]],
        colWidths=(112 * mm, 62 * mm),
        hAlign="LEFT",
    )
    total_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), pale_gold),
        ("BOX", (0, 0), (-1, -1), 0.8, gold),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.extend((
        total_table,
        Spacer(1, 7 * mm),
        Paragraph(
            "This statement includes payments verified by the institution. "
            "Please contact the finance office if you believe a payment is missing.",
            small_style,
        ),
    ))

    logo_path = os.path.join(settings.BASE_DIR, "static", "assets", "img", "Scholar .png")
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=36 * mm,
        bottomMargin=20 * mm,
        title="SCHOLAR-MIS Student Fee Statement",
        author="SCHOLAR-MIS",
    )

    def draw_page_chrome(pdf_canvas, _document):
        pdf_canvas.saveState()
        pdf_canvas.drawImage(
            logo_path,
            18 * mm,
            page_height - 25 * mm,
            width=14 * mm,
            height=14 * mm,
            preserveAspectRatio=True,
            mask="auto",
        )
        pdf_canvas.setFillColor(dark_green)
        pdf_canvas.setFont("Helvetica-Bold", 11)
        pdf_canvas.drawString(36 * mm, page_height - 16 * mm, "SCHOLAR-MIS")
        pdf_canvas.setFillColor(green)
        pdf_canvas.setFont("Helvetica", 8)
        pdf_canvas.drawString(36 * mm, page_height - 21 * mm, "STUDENT ACADEMIC MANAGEMENT")
        pdf_canvas.setStrokeColor(gold)
        pdf_canvas.setLineWidth(1.5)
        pdf_canvas.line(18 * mm, page_height - 29 * mm, page_width - 18 * mm, page_height - 29 * mm)
        pdf_canvas.setFillColor(muted)
        pdf_canvas.setFont("Helvetica", 8)
        pdf_canvas.drawString(18 * mm, 11 * mm, "SCHOLAR-MIS | Official student fee statement")
        pdf_canvas.drawRightString(
            page_width - 18 * mm, 11 * mm, f"Page {pdf_canvas.getPageNumber()}"
        )
        pdf_canvas.restoreState()

    def uncompressed_canvas(*args, **kwargs):
        kwargs["pageCompression"] = 0
        return canvas.Canvas(*args, **kwargs)

    document.build(
        story,
        onFirstPage=draw_page_chrome,
        onLaterPages=draw_page_chrome,
        canvasmaker=uncompressed_canvas,
    )
    response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="fee-statement.pdf"'
    return response


@student_required
def student_material_download(request, material_id):
    student = StudentProfile.objects.get(user=request.user)
    student_enrollment = StudentUnitEnrollment.objects.filter(
        student=student,
        unit_id=OuterRef("unit_id"),
        semester_id=OuterRef("semester_id"),
    )
    material = LearningMaterial.objects.filter(
        pk=material_id,
        published=True,
    ).annotate(student_enrolled=Exists(student_enrollment)).filter(student_enrolled=True).first()
    if material is None:
        raise Http404("Learning material not found.")
    return FileResponse(
        material.file.open("rb"),
        as_attachment=True,
        filename=os.path.basename(material.file.name),
    )


@instructor_required
def instructor_dashboard(request):
    instructor = InstructorProfile.objects.select_related("user", "department").get(user=request.user)
    units = instructor.assigned_units.select_related("course")
    pending_applications = list(Enrollment.objects.filter(
        status=Enrollment.Status.PENDING,
        course__units__in=units,
    ).select_related("course").distinct())
    students = list(StudentProfile.objects.filter(
        unit_enrollments__unit__in=units
    ).distinct().select_related("user"))
    results = list(ExaminationResult.objects.filter(
        uploaded_by=instructor,
        unit__in=units,
    ).select_related("student__user", "unit", "semester"))
    forms = {
        "material": LearningMaterialForm(instructor=instructor),
        "timetable": ExaminationTimetableForm(instructor=instructor),
        "announcement": ExaminationAnnouncementForm(instructor=instructor),
        "result": ExaminationResultForm(instructor=instructor),
    }
    student_edit_rows = [
        {"student": student, "form": InstructorStudentProfileForm(student=student)}
        for student in students
    ]
    result_edit_rows = [
        {"result": result, "form": InstructorExaminationResultEditForm(instance=result)}
        for result in results
    ]

    if request.method == "POST":
        action = request.POST.get("action")
        if action in ("application_approve", "application_reject"):
            application_id = request.POST.get("application_id")
            application = next(
                (item for item in pending_applications if str(item.pk) == application_id),
                None,
            )
            if application is None:
                raise Http404("Application is not pending for one of your assigned courses.")
            try:
                if action == "application_approve":
                    approve_enrollment(application, instructor.user, request)
                else:
                    reject_enrollment(application, instructor.user)
            except ValidationError as error:
                messages.error(request, "; ".join(error.messages))
            else:
                if action == "application_approve":
                    messages.success(
                        request,
                        f"Approved {application.student_name}; portal login or activation details were emailed.",
                    )
                else:
                    messages.success(request, f"Rejected the application from {application.student_name}.")
            return redirect("instructor-dashboard")
        elif action == "student_profile":
            student_id = request.POST.get("student_id")
            student_row = next(
                (row for row in student_edit_rows if str(row["student"].pk) == student_id),
                None,
            )
            if student_row is None:
                raise Http404("Student is not enrolled in one of your assigned units.")
            form = InstructorStudentProfileForm(
                request.POST, student=student_row["student"]
            )
            student_row["form"] = form
        elif action == "result_edit":
            result_id = request.POST.get("result_id")
            result_row = next(
                (row for row in result_edit_rows if str(row["result"].pk) == result_id),
                None,
            )
            if result_row is None:
                raise Http404("Examination result is not available for editing.")
            form = InstructorExaminationResultEditForm(
                request.POST, instance=result_row["result"]
            )
            result_row["form"] = form
        elif action == "material":
            form = LearningMaterialForm(request.POST, request.FILES, instructor=instructor)
            model_name = "learning material"
        elif action == "timetable":
            form = ExaminationTimetableForm(request.POST, instructor=instructor)
            model_name = "examination timetable"
        elif action == "announcement":
            form = ExaminationAnnouncementForm(request.POST, instructor=instructor)
            model_name = "examination announcement"
        elif action == "result":
            form = ExaminationResultForm(request.POST, instructor=instructor)
            model_name = "examination result"
        else:
            return HttpResponse("Unknown instructor dashboard action.", status=400)

        forms[action] = form
        if form.is_valid():
            if action == "student_profile":
                form.save()
                messages.success(request, "Student profile updated.")
                return redirect("instructor-dashboard")
            if action == "result_edit":
                record = form.save(commit=False)
                if request.user.has_perm("myapp.publish_examinationresult"):
                    record.published = request.POST.get("publish_result") == "on"
                record.full_clean()
                record.save()
                if record.published:
                    messages.success(request, "Examination result updated and published to the student.")
                else:
                    messages.success(request, "Examination result updated.")
                return redirect("instructor-dashboard")

            record = form.save(commit=False)
            if action == "material":
                record.instructor = instructor
            elif action == "timetable":
                record.posted_by = instructor
            elif action == "announcement":
                record.posted_by = instructor
            else:
                record.uploaded_by = instructor
                record.published = (
                    request.POST.get("publish_result") == "on"
                    and request.user.has_perm("myapp.publish_examinationresult")
                )
            record.full_clean()
            record.save()
            if action == "material":
                status_message = " and published to enrolled students" if record.published else ""
                messages.success(request, f"Material uploaded{status_message}.")
            elif action == "result":
                if record.published:
                    messages.success(request, "Result recorded and published.")
                else:
                    messages.success(request, "Result recorded as unpublished. An authorized publisher must publish it.")
            else:
                status_message = " and published to students" if record.published else ""
                messages.success(request, f"The {model_name} was saved{status_message}.")
            return redirect("instructor-dashboard")
    else:
        action = None

    context = {
        "instructor": instructor,
        "forms": forms,
        "units": units,
        "pending_applications": pending_applications,
        "students": students,
        "student_edit_rows": student_edit_rows,
        "result_edit_rows": result_edit_rows,
        "materials": LearningMaterial.objects.filter(instructor=instructor).select_related(
            "unit", "semester"
        ),
        "timetables": ExaminationTimetable.objects.filter(posted_by=instructor).select_related(
            "unit", "semester"
        ),
        "examinations": Examination.objects.filter(posted_by=instructor).select_related(
            "course", "semester"
        ),
        "results": results,
        "active_action": action,
    }

    if request.method == "POST" and not form.is_valid():
        context["active_action"] = action
        return render(request, "portal/instructor_dashboard.html", context, status=400)
    return render(request, "portal/instructor_dashboard.html", context)


@instructor_required
def instructor_material_download(request, material_id):
    instructor = InstructorProfile.objects.get(user=request.user)
    material = LearningMaterial.objects.filter(
        pk=material_id,
        instructor=instructor,
        unit__in=instructor.assigned_units.all(),
    ).first()
    if material is None:
        raise Http404("Learning material not found.")
    return FileResponse(
        material.file.open("rb"),
        as_attachment=True,
        filename=os.path.basename(material.file.name),
    )
