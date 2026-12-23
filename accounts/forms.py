from django import forms
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Department, Faculty, StudentProfile

User = get_user_model()


class StyledFormMixin:
    """Apply consistent pastel form styling classes to all widgets."""
    def _apply_widget_styles(self):
        for name, field in self.fields.items():
            widget = field.widget
            css = widget.attrs.get('class', '')
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs['class'] = (css + ' form-checkbox').strip()
            elif isinstance(widget, forms.FileInput):
                widget.attrs['class'] = (css + ' form-file').strip()
            elif isinstance(widget, forms.Select):
                widget.attrs['class'] = (css + ' form-select').strip()
            elif isinstance(widget, forms.Textarea):
                widget.attrs['class'] = (css + ' form-textarea').strip()
                widget.attrs.setdefault('rows', 3)
            else:
                widget.attrs['class'] = (css + ' form-input').strip()
            if field.required and 'placeholder' not in widget.attrs and not isinstance(widget, (forms.Select, forms.CheckboxInput, forms.FileInput)):
                widget.attrs['placeholder'] = f'Enter {field.label}'


class StudentRegistrationForm(StyledFormMixin, forms.Form):
    full_name = forms.CharField(max_length=150, label='Full Name')
    register_number = forms.CharField(max_length=50, label='Register Number')
    email = forms.EmailField(label='Email Address')
    phone_number = forms.CharField(max_length=25, label='Phone Number')
    password = forms.CharField(widget=forms.PasswordInput, label='Password')
    confirm_password = forms.CharField(widget=forms.PasswordInput, label='Confirm Password')
    department = forms.CharField(
        max_length=150,
        label='Department',
        widget=forms.TextInput(attrs={'list': 'department-options', 'placeholder': 'e.g., Computer Science'}),
    )
    degree_course = forms.CharField(max_length=150, label='Degree / Course', widget=forms.TextInput(attrs={'placeholder': 'e.g., B.E. / B.Sc. / BCA'}))
    year_of_study = forms.ChoiceField(choices=StudentProfile.YEAR_CHOICES, label='Year of Study')
    semester = forms.ChoiceField(choices=StudentProfile.SEMESTER_CHOICES, label='Semester')
    date_of_birth = forms.DateField(
        label='Date of Birth',
        widget=forms.DateInput(attrs={'type': 'date'}),
    )
    gender = forms.ChoiceField(choices=StudentProfile.GENDER_CHOICES, required=False, label='Gender')
    address = forms.CharField(widget=forms.Textarea(attrs={'rows': 2, 'placeholder': 'Optional residential address'}), required=False, label='Address')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
        self.fields['password'].widget.attrs['placeholder'] = 'Minimum 8 characters'
        self.fields['confirm_password'].widget.attrs['placeholder'] = 'Re-enter password'

    def clean_register_number(self):
        reg = self.cleaned_data['register_number'].strip().upper()
        if not reg:
            raise ValidationError('Register number is required.')
        if StudentProfile.objects.filter(register_number__iexact=reg).exists() or User.objects.filter(username__iexact=reg).exists():
            raise ValidationError('This register number is already registered.')
        return reg

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if StudentProfile.objects.filter(email__iexact=email).exists() or User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def clean_phone_number(self):
        phone = self.cleaned_data['phone_number'].strip()
        digits = ''.join(ch for ch in phone if ch.isdigit())
        if len(digits) < 7 or len(digits) > 15:
            raise ValidationError('Please enter a valid phone number (7–15 digits).')
        return phone

    def clean(self):
        cleaned = super().clean()
        password = cleaned.get('password')
        confirm_password = cleaned.get('confirm_password')
        if password and confirm_password:
            if password != confirm_password:
                self.add_error('confirm_password', 'Passwords do not match.')
            else:
                try:
                    validate_password(password)
                except ValidationError as exc:
                    self.add_error('password', exc)
        return cleaned

    def save(self):
        cd = self.cleaned_data
        reg_no = cd['register_number']
        email = cd['email']
        full_name = cd['full_name'].strip()
        parts = full_name.split(None, 1)
        first_name = parts[0] if parts else full_name
        last_name = parts[1] if len(parts) > 1 else ''

        user = User.objects.create_user(
            username=reg_no,
            email=email,
            password=cd['password'],
            first_name=first_name[:150],
            last_name=last_name[:150],
        )

        dept_name = cd['department'].strip()
        dept_obj = None
        if dept_name:
            dept_obj, _ = Department.objects.get_or_create(
                name__iexact=dept_name,
                defaults={'name': dept_name},
            ) if Department.objects.filter(name__iexact=dept_name).exists() else (
                Department.objects.create(name=dept_name), True
            )

        profile = StudentProfile.objects.create(
            user=user,
            full_name=full_name,
            register_number=reg_no,
            email=email,
            phone_number=cd['phone_number'],
            department=dept_obj,
            department_name=dept_name,
            degree_course=cd['degree_course'].strip(),
            year_of_study=cd['year_of_study'],
            semester=cd['semester'],
            date_of_birth=cd['date_of_birth'],
            gender=cd.get('gender', ''),
            address=cd.get('address', '').strip(),
        )
        return user, profile


class StudentLoginForm(StyledFormMixin, forms.Form):
    identifier = forms.CharField(
        max_length=150,
        label='Register Number or Email',
        widget=forms.TextInput(attrs={'placeholder': 'Enter Register Number or Email', 'autocomplete': 'username'}),
    )
    password = forms.CharField(
        label='Password',
        widget=forms.PasswordInput(attrs={'placeholder': 'Enter Password', 'autocomplete': 'current-password'}),
    )
    remember_me = forms.BooleanField(required=False, label='Remember me for 30 days')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
        self.user_cache = None

    def clean(self):
        cleaned = super().clean()
        identifier = (cleaned.get('identifier') or '').strip()
        password = cleaned.get('password') or ''
        if not identifier or not password:
            return cleaned

        # Resolve username via StudentProfile (register_number or email), User email, or direct username
        user_obj = None
        if '@' in identifier:
            profile = StudentProfile.objects.select_related('user').filter(email__iexact=identifier).first()
            if profile:
                user_obj = profile.user
            else:
                user_obj = User.objects.filter(email__iexact=identifier).first()
        else:
            profile = StudentProfile.objects.select_related('user').filter(register_number__iexact=identifier).first()
            if profile:
                user_obj = profile.user
            else:
                user_obj = User.objects.filter(username__iexact=identifier).first()

        if not user_obj:
            raise ValidationError('Invalid Register Number/Email or password.')

        if not user_obj.is_active:
            raise ValidationError('This account has been deactivated. Please contact the administrator.')

        user = authenticate(username=user_obj.username, password=password)
        if user is None:
            raise ValidationError('Invalid Register Number/Email or password.')

        self.user_cache = user
        return cleaned


class StudentProfileEditForm(StyledFormMixin, forms.ModelForm):
    department_text = forms.CharField(
        max_length=150,
        required=False,
        label='Department',
        widget=forms.TextInput(attrs={'list': 'department-options'}),
    )

    class Meta:
        model = StudentProfile
        fields = [
            'full_name', 'phone_number', 'email', 'date_of_birth', 'gender', 'address',
            'degree_course', 'year_of_study', 'semester', 'admission_date',
            'guardian_name', 'guardian_phone', 'emergency_contact', 'profile_picture',
        ]
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'admission_date': forms.DateInput(attrs={'type': 'date'}),
            'address': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
        if self.instance and self.instance.pk:
            self.fields['department_text'].initial = self.instance.display_department if self.instance.display_department != 'Not specified' else ''

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        qs = StudentProfile.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if qs.exists():
            raise ValidationError('This email address is already used by another account.')
        uqs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id)
        if uqs.exists():
            raise ValidationError('This email address is already used by another account.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=False)
        dept_name = (self.cleaned_data.get('department_text') or '').strip()
        if dept_name:
            dept_obj = Department.objects.filter(name__iexact=dept_name).first()
            if not dept_obj:
                dept_obj = Department.objects.create(name=dept_name)
            profile.department = dept_obj
            profile.department_name = dept_name
        if commit:
            profile.save()
            user = profile.user
            user.email = profile.email
            parts = profile.full_name.strip().split(None, 1)
            user.first_name = parts[0][:150] if parts else ''
            user.last_name = parts[1][:150] if len(parts) > 1 else ''
            user.save(update_fields=['email', 'first_name', 'last_name'])
        return profile


class StudentSettingsForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = [
            'email', 'phone_number',
            'notify_assignments', 'notify_exams', 'notify_attendance',
            'notify_fees', 'notify_events', 'notify_announcements',
            'profile_visibility',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if StudentProfile.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise ValidationError('This email address is already in use.')
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.user_id).exists():
            raise ValidationError('This email address is already in use.')
        return email

    def save(self, commit=True):
        profile = super().save(commit=commit)
        if commit:
            profile.user.email = profile.email
            profile.user.save(update_fields=['email'])
        return profile


class StyledPasswordChangeForm(StyledFormMixin, PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class DepartmentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Department
        fields = ['name', 'code', 'hod_name', 'email', 'phone', 'description']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class FacultyForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Faculty
        fields = [
            'full_name', 'employee_id', 'email', 'phone', 'department',
            'designation', 'qualification', 'specialization', 'office_room', 'is_active',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()


class AdminStudentProfileForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = StudentProfile
        fields = [
            'full_name', 'register_number', 'email', 'phone_number',
            'department', 'degree_course', 'year_of_study', 'semester',
            'date_of_birth', 'gender', 'address', 'admission_date',
            'academic_status', 'guardian_name', 'guardian_phone', 'emergency_contact',
            'profile_picture',
        ]
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'admission_date': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_widget_styles()
