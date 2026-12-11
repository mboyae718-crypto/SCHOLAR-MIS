from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views


urlpatterns = [
    path('about/', views.about, name='about'),
    path('about.html', views.about, name='about-html'),
    path('contact/', views.contact, name='contact'),
    path('contact.html', views.contact, name='contact-html'),
    path('course-details/', views.course_details, name='course-details'),
    path('course-details.html', views.course_details, name='course-details-html'),
    path('courses/', views.course, name='courses'),
    path('courses.html', views.course, name='courses-html'),
    path('enroll/', views.enroll, name='enroll'),

    path('portal/login/', views.student_login, name='student-login'),
    path('portal/activate/<uidb64>/<token>/', views.activate_student, name='activate-student'),
    path('portal/dashboard/', views.student_dashboard, name='student-dashboard'),
    path('portal/profile-photo/', views.student_profile_photo, name='student-profile-photo'),
    path('portal/fees/statement/', views.student_fee_statement, name='student-fee-statement'),
    path(
        'portal/materials/<int:material_id>/download/',
        views.student_material_download,
        name='student-material-download',
    ),
    path('portal/logout/', views.portal_logout, name='portal-logout'),
    path(
        'portal/password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name='portal/password_reset.html',
            email_template_name='portal/password_reset_email.html',
            subject_template_name='portal/password_reset_subject.txt',
            success_url=reverse_lazy('password-reset-done'),
        ),
        name='password-reset',
    ),
    path(
        'portal/password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(template_name='portal/password_reset_done.html'),
        name='password-reset-done',
    ),
    path(
        'portal/password-reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='portal/password_reset_confirm.html',
            success_url=reverse_lazy('password-reset-complete'),
        ),
        name='password_reset_confirm',
    ),
    path(
        'portal/password-reset/complete/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='portal/password_reset_complete.html'
        ),
        name='password-reset-complete',
    ),
    path('instructor/login/', views.instructor_login, name='instructor-login'),
    path('instructor/dashboard/', views.instructor_dashboard, name='instructor-dashboard'),
    path(
        'instructor/materials/<int:material_id>/download/',
        views.instructor_material_download,
        name='instructor-material-download',
    ),

    path('events/', views.events, name='events'),
    path('events.html', views.events, name='events-html'),
    path('', views.index, name='index'),
    path('index.html', views.index, name='index-html'),
    path('starter-page/', views.starter_page, name='starter-page'),
    path('starter-page.html', views.starter_page, name='starter-page-html'),
]
