from django import forms
from django.core.exceptions import ValidationError

from accounts.forms import StyledFormMixin
from .models import (
    AcademicGradingConfiguration,
    Assignment,
    AssignmentSubmission,
    Attendance,
    Course,
    Examination,
    Result,
    StudyMaterial,
    Subject,
    Timetable,
)


class CourseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ['course_name', 'course_code', 'department_name', 'semester', 'credits', 'faculty_name', 'description']
        labels = {
            'department_name': 'Department',
            'faculty_name': 'Faculty Name',
        }
        widgets = {
            'department_name': forms.TextInput(attrs={'list': 'department-options'}),
            'faculty_name': forms.TextInput(attrs={'list': 'faculty-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminCourseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ['course_name', 'course_code', 'department', 'department_name', 'semester', 'credits', 'faculty', 'faculty_name', 'description', 'owner']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class SubjectForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Subject
        fields = ['subject_name', 'subject_code', 'course', 'department', 'semester', 'credits', 'faculty', 'faculty_name', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AttendanceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ['subject_name', 'subject_code', 'date', 'session_number', 'status', 'remarks']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminAttendanceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Attendance
        fields = ['student', 'course', 'subject', 'subject_name', 'subject_code', 'date', 'session_number', 'status', 'remarks']
        widgets = {'date': forms.DateInput(attrs={'type': 'date'})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class TimetableForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Timetable
        fields = ['subject_name', 'subject_code', 'faculty_name', 'classroom', 'day', 'start_time', 'end_time', 'session_type', 'semester']
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
            'faculty_name': forms.TextInput(attrs={'list': 'faculty-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_time')
        end = cleaned.get('end_time')
        if start and end and end <= start:
            self.add_error('end_time', 'End time must be after start time.')
        return cleaned


class AdminTimetableForm(TimetableForm):
    class Meta(TimetableForm.Meta):
        fields = ['owner', 'department', 'semester', 'subject', 'subject_name', 'subject_code', 'faculty_name', 'classroom', 'day', 'start_time', 'end_time', 'session_type']


class AssignmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Assignment
        fields = ['title', 'subject_name', 'description', 'assigned_date', 'due_date', 'faculty_name', 'max_marks', 'attachment', 'allow_resubmission']
        widgets = {
            'assigned_date': forms.DateInput(attrs={'type': 'date'}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
            'faculty_name': forms.TextInput(attrs={'list': 'faculty-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        assigned = cleaned.get('assigned_date')
        due = cleaned.get('due_date')
        if assigned and due and due < assigned:
            self.add_error('due_date', 'Due date cannot be earlier than assigned date.')
        return cleaned


class AdminAssignmentForm(AssignmentForm):
    class Meta(AssignmentForm.Meta):
        fields = ['owner', 'department', 'semester', 'title', 'subject', 'subject_name', 'description', 'assigned_date', 'due_date', 'faculty_name', 'max_marks', 'attachment', 'allow_resubmission']


class AssignmentSubmissionForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = AssignmentSubmission
        fields = ['uploaded_file', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 4, 'placeholder': 'Optional submission notes or comments'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AssignmentEvaluationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = AssignmentSubmission
        fields = ['marks_obtained', 'feedback', 'is_evaluated']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class StudyMaterialForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = StudyMaterial
        fields = ['title', 'subject_name', 'description', 'file', 'semester']
        widgets = {
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminStudyMaterialForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = StudyMaterial
        fields = ['title', 'subject', 'subject_name', 'department', 'semester', 'description', 'file', 'is_shared']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class ExaminationForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Examination
        fields = ['exam_name', 'exam_type', 'subject_name', 'subject_code', 'exam_date', 'start_time', 'end_time', 'exam_hall', 'max_marks', 'instructions', 'semester']
        widgets = {
            'exam_date': forms.DateInput(attrs={'type': 'date'}),
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_time')
        end = cleaned.get('end_time')
        if start and end and end <= start:
            self.add_error('end_time', 'End time must be after start time.')
        return cleaned


class AdminExaminationForm(ExaminationForm):
    class Meta(ExaminationForm.Meta):
        fields = ['owner', 'department', 'semester', 'exam_name', 'exam_type', 'subject', 'subject_name', 'subject_code', 'exam_date', 'start_time', 'end_time', 'exam_hall', 'max_marks', 'instructions']


class GradingConfigForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = AcademicGradingConfiguration
        fields = ['grade_label', 'min_percentage', 'max_percentage', 'grade_point', 'description', 'is_pass', 'order']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean(self):
        cleaned = super().clean()
        lo = cleaned.get('min_percentage')
        hi = cleaned.get('max_percentage')
        if lo is not None and hi is not None and hi < lo:
            self.add_error('max_percentage', 'Maximum percentage must be greater than or equal to minimum percentage.')
        return cleaned


class ResultForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Result
        fields = [
            'subject_name', 'subject_code', 'semester', 'exam_type',
            'internal_marks', 'assignment_marks', 'practical_marks', 'theory_marks',
            'max_total_marks', 'credits', 'grade', 'grade_points', 'remarks',
        ]
        widgets = {
            'subject_name': forms.TextInput(attrs={'list': 'subject-options'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
        if AcademicGradingConfiguration.objects.exists():
            self.fields['grade'].help_text = 'Auto-calculated from grading configuration on save.'
            self.fields['grade_points'].help_text = 'Auto-calculated from grading configuration on save.'
        else:
            self.fields['grade'].help_text = 'No grading configuration set by admin yet. You may enter grade manually.'
            self.fields['grade_points'].help_text = 'Enter grade points manually or ask admin to configure grading bands.'

    def clean(self):
        cleaned = super().clean()
        total = (
            (cleaned.get('internal_marks') or 0)
            + (cleaned.get('assignment_marks') or 0)
            + (cleaned.get('practical_marks') or 0)
            + (cleaned.get('theory_marks') or 0)
        )
        max_total = cleaned.get('max_total_marks') or 0
        if max_total > 0 and total > max_total:
            raise ValidationError(f'Sum of marks ({total}) cannot exceed maximum total marks ({max_total}).')
        return cleaned


class AdminResultForm(ResultForm):
    class Meta(ResultForm.Meta):
        fields = [
            'student', 'subject', 'subject_name', 'subject_code', 'semester', 'exam_type',
            'internal_marks', 'assignment_marks', 'practical_marks', 'theory_marks',
            'max_total_marks', 'credits', 'grade', 'grade_points', 'remarks',
        ]
