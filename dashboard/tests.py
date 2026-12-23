from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Department, Faculty, StudentProfile
from academics.models import (
    AcademicGradingConfiguration,
    Assignment,
    AssignmentSubmission,
    Attendance,
    Course,
    Examination,
    Result,
    StudyMaterial,
    Timetable,
)
from services.models import (
    Announcement,
    CollegeEvent,
    EventRegistration,
    Feedback,
    FeeRecord,
    LeaveApplication,
    LibraryBook,
    Notification,
    PaymentRecord,
    SupportRequest,
)

User = get_user_model()


class StudentManagementEndToEndTests(TestCase):
    def _register_student(self, reg_no, email, name='Test Student', password='StrongPassword#2026'):
        return self.client.post(reverse('accounts:register'), {
            'full_name': name,
            'register_number': reg_no,
            'email': email,
            'phone_number': '9876543210',
            'password': password,
            'confirm_password': password,
            'department': 'Computer Science',
            'degree_course': 'B.E.',
            'year_of_study': '2',
            'semester': '3',
            'date_of_birth': '2005-05-15',
            'gender': 'Female',
            'address': '123 Campus Road',
        }, follow=False)

    def test_01_registration_login_and_dashboard_empty_state(self):
        # Register on a completely empty DB
        res = self._register_student('REG2026001', 'studenta@example.com', 'Student Alpha')
        self.assertRedirects(res, reverse('accounts:login'))
        self.assertTrue(StudentProfile.objects.filter(register_number='REG2026001').exists())
        self.assertTrue(Department.objects.filter(name='Computer Science').exists())

        # Duplicate reg number or email rejected
        dup_res = self._register_student('REG2026001', 'other@example.com')
        self.assertEqual(dup_res.status_code, 200)
        dup_email = self._register_student('REG2026099', 'studenta@example.com')
        self.assertEqual(dup_email.status_code, 200)

        # Login with register number
        login_res = self.client.post(reverse('accounts:login'), {
            'identifier': 'REG2026001',
            'password': 'StrongPassword#2026',
            'remember_me': 'on',
        })
        self.assertRedirects(login_res, reverse('dashboard:home'))

        # Empty dashboard shows honest empty states
        dash = self.client.get(reverse('dashboard:home'))
        self.assertEqual(dash.status_code, 200)
        self.assertContains(dash, 'Welcome back, Student Alpha!')
        self.assertContains(dash, 'No data available yet.')

        # Logout and login with email
        out = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(out, reverse('accounts:login'))
        login_email = self.client.post(reverse('accounts:login'), {
            'identifier': 'studenta@example.com',
            'password': 'StrongPassword#2026',
        })
        self.assertRedirects(login_email, reverse('dashboard:home'))

    def test_02_all_student_modules_crud_and_persistence(self):
        self._register_student('REG2026002', 'alpha@example.com', 'Alpha One')
        self.client.post(reverse('accounts:login'), {'identifier': 'REG2026002', 'password': 'StrongPassword#2026'})
        user = User.objects.get(username='REG2026002')

        # Course CRUD
        self.client.post(reverse('academics:course_create'), {
            'course_name': 'Data Structures',
            'course_code': 'CS201',
            'department_name': 'Computer Science',
            'semester': '3',
            'credits': '4.0',
            'faculty_name': 'Dr. Rao',
            'description': 'Trees, graphs, sorting.',
        })
        course = Course.objects.get(owner=user)
        self.assertEqual(self.client.get(reverse('academics:course_detail', args=[course.pk])).status_code, 200)
        self.client.post(reverse('academics:course_edit', args=[course.pk]), {
            'course_name': 'Data Structures & Algorithms',
            'course_code': 'CS201',
            'department_name': 'Computer Science',
            'semester': '3',
            'credits': '4.0',
            'faculty_name': 'Dr. Rao',
            'description': 'Updated description.',
        })
        course.refresh_from_db()
        self.assertEqual(course.course_name, 'Data Structures & Algorithms')

        # Attendance CRUD + low attendance alert
        today = timezone.localdate()
        self.client.post(reverse('academics:attendance_create'), {
            'subject_name': 'CS201', 'subject_code': 'CS201',
            'date': today.isoformat(), 'session_number': 1, 'status': 'Absent', 'remarks': 'Sick',
        })
        self.assertEqual(Attendance.objects.filter(student=user).count(), 1)
        self.assertTrue(Notification.objects.filter(recipient=user, category='attendance').exists())
        self.assertEqual(self.client.get(reverse('academics:attendance_calendar')).status_code, 200)

        # Timetable CRUD
        self.client.post(reverse('academics:timetable_create'), {
            'subject_name': 'CS201', 'subject_code': 'CS201', 'faculty_name': 'Dr. Rao',
            'classroom': 'B-204', 'day': today.strftime('%A'),
            'start_time': '09:00', 'end_time': '10:00', 'session_type': 'Lecture', 'semester': '3',
        })
        self.assertEqual(Timetable.objects.filter(owner=user).count(), 1)

        # Assignment + Submission
        due = (today + timedelta(days=5)).isoformat()
        self.client.post(reverse('academics:assignment_create'), {
            'title': 'Linked List Lab', 'subject_name': 'CS201', 'description': 'Implement doubly linked list',
            'assigned_date': today.isoformat(), 'due_date': due, 'faculty_name': 'Dr. Rao',
            'max_marks': '20.00', 'allow_resubmission': 'on',
        })
        asgn = Assignment.objects.get(owner=user)
        sub_file = SimpleUploadedFile('solution.txt', b'sample solution', content_type='text/plain')
        self.client.post(reverse('academics:assignment_submit', args=[asgn.pk]), {
            'uploaded_file': sub_file, 'notes': 'Done!',
        })
        sub = AssignmentSubmission.objects.get(assignment=asgn, student=user)
        self.assertEqual(self.client.get(reverse('academics:submission_download', args=[sub.pk])).status_code, 200)

        # Study Material upload & download
        mat_file = SimpleUploadedFile('notes.pdf', b'%PDF-1.4 sample', content_type='application/pdf')
        self.client.post(reverse('academics:material_create'), {
            'title': 'Unit 1 Notes', 'subject_name': 'CS201', 'description': 'PDF notes',
            'file': mat_file, 'semester': '3',
        })
        mat = StudyMaterial.objects.get(uploaded_by=user)
        self.assertEqual(self.client.get(reverse('academics:material_download', args=[mat.pk])).status_code, 200)

        # Examination + CSV Download
        self.client.post(reverse('academics:exam_create'), {
            'exam_name': 'Internal 1', 'exam_type': 'Internal', 'subject_name': 'CS201',
            'subject_code': 'CS201', 'exam_date': (today + timedelta(days=10)).isoformat(),
            'start_time': '10:00', 'end_time': '11:30', 'exam_hall': 'H1', 'max_marks': '50.00',
            'instructions': 'Bring ID card', 'semester': '3',
        })
        csv_res = self.client.get(reverse('academics:exam_download'))
        self.assertEqual(csv_res.status_code, 200)
        self.assertIn(b'Internal 1', csv_res.content)

        # Results + Marksheet + Grading Config
        AcademicGradingConfiguration.objects.create(
            grade_label='A', min_percentage=Decimal('80.00'), max_percentage=Decimal('100.00'),
            grade_point=Decimal('9.00'), is_pass=True, order=1,
        )
        self.client.post(reverse('academics:result_create'), {
            'subject_name': 'CS201', 'subject_code': 'CS201', 'semester': '3', 'exam_type': 'Semester',
            'internal_marks': '20', 'assignment_marks': '10', 'practical_marks': '15', 'theory_marks': '40',
            'max_total_marks': '100', 'credits': '4.0', 'remarks': '',
        })
        res_obj = Result.objects.get(student=user)
        self.assertEqual(res_obj.total_marks, Decimal('85.00'))
        self.assertEqual(res_obj.grade, 'A')
        self.assertEqual(res_obj.grade_points, Decimal('9.00'))
        self.assertEqual(self.client.get(reverse('academics:marksheet')).status_code, 200)

        # Fee + Payment + Receipt
        self.client.post(reverse('services:fee_create'), {
            'title': 'Semester 3 Tuition', 'category': 'Tuition', 'semester': '3',
            'total_amount': '1000.00', 'paid_amount': '0.00', 'due_date': (today + timedelta(days=20)).isoformat(),
        })
        fee = FeeRecord.objects.get(student=user)
        self.client.post(reverse('services:payment_create', args=[fee.pk]), {
            'amount_paid': '400.00', 'payment_date': today.isoformat(),
            'payment_method': 'UPI', 'transaction_reference': 'TXN123',
        })
        fee.refresh_from_db()
        self.assertEqual(fee.paid_amount, Decimal('400.00'))
        self.assertEqual(fee.status, 'Partial')
        pay = PaymentRecord.objects.get(fee_record=fee)
        self.assertEqual(self.client.get(reverse('services:receipt_view', args=[pay.pk])).status_code, 200)

        # Leave apply + cancel
        self.client.post(reverse('services:leave_create'), {
            'leave_type': 'Sick Leave', 'start_date': today.isoformat(),
            'end_date': (today + timedelta(days=1)).isoformat(), 'reason': 'Fever',
        })
        lv = LeaveApplication.objects.get(student=user)
        self.client.post(reverse('services:leave_cancel', args=[lv.pk]))
        lv.refresh_from_db()
        self.assertEqual(lv.status, 'Cancelled')

        # Feedback + Support
        self.client.post(reverse('services:feedback_create'), {
            'subject': 'Portal Feedback', 'category': 'Feedback', 'description': 'Clean UI!', 'rating': 5,
        })
        self.client.post(reverse('services:support_create'), {
            'subject': 'Need Help', 'category': 'Technical Issue', 'priority': 'Normal', 'description': 'Sample issue',
        })
        self.assertEqual(Feedback.objects.filter(student=user).count(), 1)
        self.assertEqual(SupportRequest.objects.filter(student=user).count(), 1)

        # Charts API + Global Search + Profile + Settings
        charts = self.client.get(reverse('dashboard:charts_api'))
        self.assertEqual(charts.status_code, 200)
        self.assertEqual(charts.json()['attendance']['labels'], ['CS201'])
        self.assertEqual(self.client.get(reverse('dashboard:search') + '?q=CS201').status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)
        self.assertEqual(self.client.get(reverse('accounts:settings')).status_code, 200)
        self.assertEqual(self.client.get(reverse('services:library_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('services:event_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('services:announcement_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('services:notification_list')).status_code, 200)

        # Verify deletion removes record cleanly
        self.client.post(reverse('academics:course_delete', args=[course.pk]))
        self.assertFalse(Course.objects.filter(pk=course.pk).exists())

    def test_03_student_data_isolation_and_admin_authorization(self):
        self._register_student('STU001', 'stu1@example.com', 'Student One')
        self._register_student('STU002', 'stu2@example.com', 'Student Two')
        u1 = User.objects.get(username='STU001')
        u2 = User.objects.get(username='STU002')

        # Student 1 creates private records
        c1 = Course.objects.create(owner=u1, course_name='Private Course 1', course_code='PRIV1', semester='3')
        att1 = Attendance.objects.create(student=u1, subject_name='PRIV1', status='Present')
        fee1 = FeeRecord.objects.create(student=u1, title='Private Fee', total_amount=Decimal('500'))
        res1 = Result.objects.create(student=u1, subject_name='PRIV1', semester='3', theory_marks=Decimal('70'))
        pay1 = PaymentRecord.objects.create(fee_record=fee1, student=u1, amount_paid=Decimal('100'))
        lv1 = LeaveApplication.objects.create(student=u1, start_date=timezone.localdate(), end_date=timezone.localdate(), reason='Private')

        # Log in as Student 2
        self.client.post(reverse('accounts:login'), {'identifier': 'STU002', 'password': 'StrongPassword#2026'})

        # Student 2 CANNOT access/modify/delete Student 1's records
        self.assertEqual(self.client.get(reverse('academics:course_detail', args=[c1.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('academics:course_edit', args=[c1.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('academics:course_delete', args=[c1.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('academics:attendance_edit', args=[att1.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('academics:attendance_delete', args=[att1.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('services:fee_edit', args=[fee1.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('services:receipt_view', args=[pay1.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse('academics:result_edit', args=[res1.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('services:leave_cancel', args=[lv1.pk])).status_code, 404)

        # Student 2 CANNOT access Admin Dashboard
        self.assertEqual(self.client.get(reverse('dashboard:admin_home')).status_code, 403)
        self.assertEqual(self.client.get(reverse('dashboard:admin_module_list', args=['students'])).status_code, 403)

        # Student 1's dashboard data stays intact
        self.assertTrue(Course.objects.filter(pk=c1.pk).exists())
        self.assertTrue(Attendance.objects.filter(pk=att1.pk).exists())

    def test_04_admin_dashboard_all_modules_and_review_flows(self):
        admin = User.objects.create_superuser('admin', 'admin@example.com', 'AdminPass#2026')
        self._register_student('STU010', 'stu10@example.com', 'Student Ten')
        stu = User.objects.get(username='STU010')
        lv = LeaveApplication.objects.create(student=stu, start_date=timezone.localdate(), end_date=timezone.localdate(), reason='Event')

        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse('dashboard:admin_home')).status_code, 200)

        # Every admin module list loads cleanly with 200
        from dashboard.admin_registry import ADMIN_MODULES
        for slug in ADMIN_MODULES.keys():
            resp = self.client.get(reverse('dashboard:admin_module_list', args=[slug]))
            self.assertEqual(resp.status_code, 200, f'Admin module failed: {slug}')

        # Admin approves leave -> auto-creates student Notification
        self.client.post(reverse('dashboard:admin_module_edit', args=['leaves', lv.pk]), {
            'status': 'Approved',
            'admin_remarks': 'Approved for symposium.',
        })
        lv.refresh_from_db()
        self.assertEqual(lv.status, 'Approved')
        self.assertTrue(Notification.objects.filter(recipient=stu, category='leave').exists())

        # Admin toggles student account active/inactive
        prof = StudentProfile.objects.get(user=stu)
        self.client.post(reverse('dashboard:admin_toggle_student_active', args=[prof.pk]))
        stu.refresh_from_db()
        self.assertFalse(stu.is_active)

        # Admin creates CSV export
        csv_resp = self.client.get(reverse('dashboard:admin_module_list', args=['students']) + '?export=csv')
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn(b'STU010', csv_resp.content)
