"""
Seed MES T.O. Abdulla Memorial College, Kunnukara.

    python seed_mes_kunnukara.py --dry-run   # show what would change, write nothing
    python seed_mes_kunnukara.py             # apply

Safe to re-run. A course that is no longer offered is removed only when it has
no applications and no seats configured, because deleting a Course also
deletes every Application that points at it.
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import AddonCourse, College, Course

SLUG = 'mes-kunnukara'

LSCM = 'Logistics and Supply Chain Management'
HOSPITAL = 'Hospital Administration'
AVIATION = 'Aviation and Hospitality Management'
AI_ML = 'Artificial Intelligence and Machine Learning'
CYBER = 'Cyber Security and Ethical Hacking'

# (course name, description, add-on courses)
COURSES = [
    ('B.Com (Bachelor of Commerce)',
     'Accounting, finance, taxation and business law.',
     ['GST, SAP and Microsoft', LSCM, HOSPITAL, AVIATION, AI_ML, CYBER,
      'Finance with CMA (USA)', 'ACCA (9 Paper Exemption)']),
    ('BBA (Bachelor of Business Administration)',
     'Management, marketing, finance and how organisations are run.',
     [LSCM, HOSPITAL, AVIATION]),
    ('BCA (Bachelor of Computer Applications)',
     'Programming, databases, networking and web development.',
     [AI_ML, CYBER]),
    ('B.Sc. Artificial Intelligence',
     'Programming, data and machine learning, and how AI systems are built.',
     [CYBER]),
    ('B.A. English',
     'English language, literature and communication.',
     [HOSPITAL, AVIATION]),
    ('B.Sc. Psychology',
     'Behaviour, thinking and mental health, studied scientifically.',
     [HOSPITAL]),
]

COLLEGE = {
    'name': 'MES T.O. Abdulla Memorial College, Kunnukara',
    'description': (
        'A self-financing college of the Muslim Educational Society in Kunnukara, '
        'affiliated to Mahatma Gandhi University, Kottayam, and teaching since 2004.'
    ),
    'theme_color': '#05754D',
    'logo_url': '/static/admission_system/images/logos/logo_mes.png',
    'affiliation': 'Affiliated to Mahatma Gandhi University, Kottayam',
    'address': 'Kunnukara P.O., Aluva, Ernakulam, Kerala - 683578',
    'phone': '0484 2574957, 8078713013',
    'email': 'mescollegekunnukara@gmail.com',
    'website': 'https://www.mestoamcollegekunnukara.com',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug=SLUG, defaults=COLLEGE)
        print(f"{'Created' if created else 'Updated'}: {college.name}")

        for name, description, addons in COURSES:
            course, is_new = Course.objects.update_or_create(
                college=college, name=name, defaults={'description': description}
            )
            for addon in addons:
                AddonCourse.objects.get_or_create(course=course, name=addon)
            print(f"  {'+' if is_new else '='} {name} ({len(addons)} add-ons)")

        offered = [name for name, _, _ in COURSES]
        for course in college.courses.exclude(name__in=offered):
            applications = course.applications.count()
            has_seats = course.seat_allocations.filter(total_seats__gt=0).exists()
            if applications or has_seats:
                print(f"  ! kept {course.name}: {applications} application(s), "
                      f"seats set for some academic year: {has_seats}. Review it in Django admin.")
            else:
                print(f"  - removed {course.name}")
                course.delete()

        if dry_run:
            transaction.set_rollback(True)
            print('\nDry run: nothing was saved.')


if __name__ == '__main__':
    seed(dry_run='--dry-run' in sys.argv[1:])
