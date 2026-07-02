import json
import requests
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render, reverse
from django.views.decorators.csrf import csrf_exempt
from .EmailBackend import EmailBackend
from .models import Attendance, Session, Subject, Student, Course, Marks1
from sklearn.tree import DecisionTreeClassifier
import pickle


def login_page(request):
    if request.user.is_authenticated:
        if request.user.user_type == '1':
            return redirect(reverse("admin_home"))
        elif request.user.user_type == '2':
            return redirect(reverse("staff_home"))
        else:
            return redirect(reverse("student_home"))
    return render(request, 'main_app/login.html')

# Login authentication
def doLogin(request, **kwargs):
    if request.method != 'POST':
        return HttpResponse("<h4>Denied</h4>")
    else:
        # Google reCAPTCHA verification
        captcha_token = request.POST.get('g-recaptcha-response')
        captcha_url = "https://www.google.com/recaptcha/api/siteverify"
        captcha_key = "6LfswtgZAAAAABX9gbLqe-d97qE2g1JP8oUYritJ"
        data = {'secret': captcha_key, 'response': captcha_token}

        try:
            captcha_server = requests.post(url=captcha_url, data=data)
            response = json.loads(captcha_server.text)
            if not response['success']:
                messages.error(request, 'Invalid Captcha. Try Again')
                return redirect('/')
        except:
            messages.error(request, 'Captcha could not be verified. Try Again')
            return redirect('/')

        # Authenticate user
        user = EmailBackend.authenticate(request, username=request.POST.get('email'), password=request.POST.get('password'))
        if user:
            login(request, user)
            if user.user_type == '1':
                return redirect(reverse("admin_home"))
            elif user.user_type == '2':
                return redirect(reverse("staff_home"))
            else:
                return redirect(reverse("student_home"))
        else:
            messages.error(request, "Invalid details")
            return redirect("/")

# Logout user
def logout_user(request):
    if request.user:
        logout(request)
    return redirect("/")

# Get attendance data
@csrf_exempt
def get_attendance(request):
    subject_id = request.POST.get('subject')
    session_id = request.POST.get('session')
    try:
        subject = get_object_or_404(Subject, id=subject_id)
        session = get_object_or_404(Session, id=session_id)
        attendance = Attendance.objects.filter(subject=subject, session=session)
        attendance_list = []
        for attd in attendance:
            data = {"id": attd.id, "attendance_date": str(attd.date), "session": attd.session.id}
            attendance_list.append(data)
        return JsonResponse(json.dumps(attendance_list), safe=False)
    except Exception as e:
        return None

# Display students, courses, and subjects for recommendations
def display(request):
    students = Student.objects.all()
    courses = Course.objects.all()
    subject = Subject.objects.all()
    context = {
        'display_key': students,
        'courses': courses,
        'subject': subject,
    }
    return render(request, 'hod_template/recommend.html', context)
from .models import Marks1, Student, Course
from main_app.models import Course
Course.objects.all()
from django.shortcuts import get_object_or_404


from django.shortcuts import render, get_object_or_404
from .models import Marks1, Student, Course
from django.shortcuts import render, get_object_or_404
from .models import Marks1, Student, Course

# def mark_list(request):
#     if request.method == 'POST':
#         user_email = request.POST.get('user_email')
#         student = get_object_or_404(Student, admin__email=user_email)
#         course_id = request.POST.get('course')
#         course = get_object_or_404(Course, id=course_id)

#         part_time_job = request.POST.get('part_time_job') == 'on'
#         absence_days = int(request.POST.get('absence_days'))
#         extracurricular_activities = request.POST.get('extracurricular_activities') == 'on'
#         weekly_self_study_hours = int(request.POST.get('weekly_self_study_hours'))
#         total_score = float(request.POST.get('total_score'))
#         average_score = float(request.POST.get('average_score'))

#         if average_score >= 50:
#             reason = "Passed due to satisfactory performance."
#         else:
#             reason = "Failed due to low average score."

#         Marks1.objects.create(
#             student=student,
#             course=course,
#             part_time_job=part_time_job,
#             absence_days=absence_days,
#             extracurricular_activities=extracurricular_activities,
#             weekly_self_study_hours=weekly_self_study_hours,
#             total_score=total_score,
#             average_score=average_score,
#             predicted_reason=reason
#         )

#     # Show all stored student mark details (not just failed ones)
#     all_marks = Marks1.objects.select_related('student__admin', 'course')
#     data = []
#     for mark in all_marks:
#         data.append({
#             'email': mark.student.admin.email,
#             'course': mark.course.name,
#             'total': mark.total_score,
#             'average': mark.average_score,
#             'predicted_reason': mark.predicted_reason
#         })
#     data = Marks1.objects.select_related('student__admin', 'course')
#     context = {
#         'success': request.method == 'POST',
#         'all_students': data,
#     }
#     return render(request, 'hod_template/add_student_marklist.html', context)
from django.shortcuts import render, redirect, get_object_or_404
from django.conf import settings
from django.contrib import messages
from .models import Marks1, CustomUser, Student, Course, Subject
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score
import pandas as pd
import os

def mark_list(request):
    context = {}

    if request.method == 'POST':
        email = request.POST.get('user_email')
        course_id = request.POST.get('course')
        part_time_job = request.POST.get('part_time_job') == 'true'
        absence_days = int(request.POST.get('absence_days', 0))
        extracurricular = request.POST.get('extracurricular_activities') == 'true'
        study_hours = int(request.POST.get('weekly_self_study_hours', 0))
        total_score = float(request.POST.get('total_score', 0))
        average_score = float(request.POST.get('average_score', 0))

        # Load dataset
        file_path = os.path.join(settings.BASE_DIR, 'main_app', 'final_student_data_with_predictions_and_reasons.csv')
        df = pd.read_csv(file_path)

        # Try to find the matching student row
        matched_row = df[df['email'] == email]

        if not matched_row.empty:
            reason = matched_row.iloc[0].get('predicted_reason', 'Not available')
            if reason == 'Not available':
                reason = "Passed due to satisfactory performance." if average_score >= 50 else "Failed due to low average score."
        else:
            reason = "Passed due to satisfactory performance." if average_score >= 50 else "Failed due to low average score."

        # Save to DB
        student_user = CustomUser.objects.get(email=email)
        student = Student.objects.get(admin=student_user)
        course = Course.objects.get(id=course_id)

        mark_entry = Marks1.objects.create(
            student=student,
            course=course,
            part_time_job=part_time_job,
            absence_days=absence_days,
            extracurricular_activities=extracurricular,
            weekly_self_study_hours=study_hours,
            total_score=total_score,
            average_score=average_score,
            predicted_reason=reason
        )

        # Optional: Subject-wise score saving
        subjects = Subject.objects.all()
        for subject in subjects:
            subject_score = float(request.POST.get(f"subject_{subject.id}", 0))
            mark_entry.subjects.add(subject, through_defaults={'score': subject_score})  # Only if ManyToMany with `through`

        context['success'] = True

    # Show all stored marks
    all_marks = Marks1.objects.select_related('student__admin', 'course')
    context['all_students'] = all_marks

    # ML and dataset logic
    csv_path = os.path.join(settings.BASE_DIR, 'main_app', 'final_student_data_with_predictions_and_reasons.csv')
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        context['dataset_table'] = df.to_dict(orient='records')
        context['dataset_columns'] = df.columns.tolist()

        if 'passed' in df.columns:
            X = df.drop(columns=['email', 'course', 'total', 'average', 'predicted_reason', 'passed'], errors='ignore')
            X = X.apply(LabelEncoder().fit_transform)
            y = df['passed'].apply(lambda x: 1 if x == 'yes' else 0)

            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            clf = RandomForestClassifier(n_estimators=100, random_state=42)
            clf.fit(X_train, y_train)

            df['predicted_pass'] = clf.predict(X)
            y_pred = clf.predict(X_test)
            accuracy = accuracy_score(y_test, y_pred)
            context['accuracy'] = round(accuracy * 100, 2)

            # Sample failed students
            sample_students = df[df['passed'] == 'no']
            sample_result = pd.DataFrame({
                'email': sample_students['email'],
                'total': sample_students['total'],
                'average': sample_students['average'],
                'predicted_reason': sample_students['predicted_reason'],
            })
            context['failed_students'] = sample_result.to_dict(orient='records')
    else:
        context['error'] = "Default dataset not found."

    return render(request, 'hod_template/add_student_marklist.html', context)

def delete_mark(request, mark_id):
    mark = get_object_or_404(Marks1, id=mark_id)
    mark.delete()
    messages.success(request, "Mark entry deleted successfully.")
    return redirect('mark_list')

def prediction_results(request):
    all_marks = Marks1.objects.select_related('student__admin', 'course')
    failed_students = all_marks.filter(average_score__lt=50)

    data = []
    for mark in failed_students:
        data.append({
            'email': mark.student.admin.email,
            'course': mark.course.name,
            'total': mark.total_score,
            'average': mark.average_score,
            'predicted_reason': mark.predicted_reason
        })

    context = {
        'accuracy': 85,  # Dummy example if model used
        'failed_students': data
    }

    return render(request, 'hod_template/add_student_marklist.html', context)

#         except Exception as e:
#             return render(request, 'hod_template/add_student_marklist.html', {'error': f"Error occurred: {e}"})
    
#     return render(request, 'hod_template/add_student_marklist.html')

# Show student details and their marks
# def student_details(request):
#     students = Student.objects.all()
#     courses = Course.objects.all()
#     marks = Marks1.objects.all()

#     context = {
#         'display_key': students,
#         'courses': courses,
#         'marks': marks,
#     }

#     return render(request, 'hod_template/add_student_marklist.html', context)

# Firebase JS for push notifications
def showFirebaseJS(request):
    data = """
    // Firebase service worker code for notifications
    importScripts('https://www.gstatic.com/firebasejs/7.22.1/firebase-app.js');
    importScripts('https://www.gstatic.com/firebasejs/7.22.1/firebase-messaging.js');
    firebase.initializeApp({
        apiKey: "YOUR_API_KEY",
        authDomain: "YOUR_AUTH_DOMAIN",
        databaseURL: "YOUR_DATABASE_URL",
        projectId: "YOUR_PROJECT_ID",
        storageBucket: "YOUR_STORAGE_BUCKET",
        messagingSenderId: "YOUR_MESSAGING_SENDER_ID",
        appId: "YOUR_APP_ID",
        measurementId: "YOUR_MEASUREMENT_ID"
    });
    const messaging = firebase.messaging();
    messaging.setBackgroundMessageHandler(function (payload) {
        const notification = JSON.parse(payload);
        const notificationOption = { body: notification.body, icon: notification.icon }
        return self.registration.showNotification(payload.notification.title, notificationOption);
    });
    """
    return HttpResponse(data, content_type='application/javascript')
import pandas as pd
# from sklearn.model_selection import train_test_split
# from sklearn.ensemble import RandomForestClassifier
# from sklearn.preprocessing import LabelEncoder
# from sklearn.metrics import classification_report, accuracy_score
# from django.shortcuts import render
# from django.conf import settings  # ✅ this line fixes the error
# import os
# def process_default_student_data(request):
#     context = {}
#     csv_path = os.path.join(settings.BASE_DIR, 'main_app', 'final_student_data_with_predictions_and_reasons.csv')

#     if os.path.exists(csv_path):
#         df = pd.read_csv(csv_path)

#         if 'passed' in df.columns:
#             email_col = df['email']
#             reason_col = df['predicted_reason']

#             drop_columns = ['email', 'predicted_reason', 'total', 'average']
#             X = df.drop(columns=drop_columns, errors='ignore')
#             X = X.apply(LabelEncoder().fit_transform)
#             y = df['passed'].apply(lambda x: 1 if x == 'yes' else 0)

#             X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

#             clf = RandomForestClassifier(n_estimators=100, random_state=42)
#             clf.fit(X_train, y_train)

#             df['predicted_pass'] = clf.predict(X)

#             y_pred = clf.predict(X_test)
#             accuracy = accuracy_score(y_test, y_pred)

#             # Get failed students
#             failed_students_df = df[df['predicted_pass'] == 0]
#             sample_students = failed_students_df

#             data = []
#             for idx in sample_students.index:
#                 data.append({
#                     'email': email_col[idx],
#                     'total': df.loc[idx, 'total'],
#                     'average': df.loc[idx, 'average'],
#                     'reason_for_pass_fail': reason_col[idx]
#                 })

#             context = {
#                 'accuracy': round(accuracy * 100, 2),
#                 'failed_students': data
#             }

#     return render(request, 'hod_template/add_student_marklist.html', context)
