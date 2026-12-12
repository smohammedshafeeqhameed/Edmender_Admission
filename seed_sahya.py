"""
Seed Sahya Arts and Science College, Wandoor.

    python seed_sahya.py --dry-run   # show what would change, write nothing
    python seed_sahya.py             # apply

Safe to re-run; it only creates or updates, and never deletes.
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import AddonCourse, College, Course

LSCM = 'Logistics and Supply Chain Management'
HOSPITAL = 'Hospital Administration'
AVIATION = 'Aviation and Airport Management'
AI_ML = 'Artificial Intelligence and Machine Learning'
CYBER = 'Cyber Security and Ethical Hacking'

# (course name, description, add-on courses)
COURSES = [
    ('B.Com (Bachelor of Commerce)', 'Accounting, finance, taxation and business law.',
     [HOSPITAL, LSCM, AVIATION, 'ACCA']),
    ('BBA (Bachelor of Business Administration)', 'Management, marketing, finance and how organisations are run.',
     [HOSPITAL, LSCM, AVIATION]),
    ('BCA (Bachelor of Computer Applications)', 'Programming, databases, networking and web development.',
     [CYBER, AI_ML]),
    ('B.Sc. Psychology', 'Behaviour, thinking and mental health, studied scientifically.',
     [HOSPITAL]),
    ('B.A. English', 'English language, literature and communication.',
     [HOSPITAL, AVIATION]),
]

COLLEGE = {
    'name': 'Sahya Arts and Science College',
    'description': (
        'An arts and science college at Palamadam, Wandoor, affiliated to the University of Calicut '
        'and run by the Sahya Pravasi Cooperative Society since 2013.'
    ),
    'theme_color': '#2F3691',
    'logo_url': '/static/admission_system/images/logos/sahya_logo_crest.png',
    'affiliation': 'Affiliated to the University of Calicut',
    'address': 'Palamadam, Karad P.O., Wandoor, Malappuram, Kerala - 679339',
    'phone': '9207246555, 9526246555, 9061246555',
    'email': 'sahyacollege@gmail.com',
    'website': 'https://sahyacollege.ac.in',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug='sahya', defaults=COLLEGE)
        print(f"{'Created' if created else 'Updated'}: {college.name}")
        for name, description, addons in COURSES:
            course, is_new = Course.objects.update_or_create(
                college=college, name=name, defaults={'description': description}
            )
            for addon in addons:
                AddonCourse.objects.get_or_create(course=course, name=addon)
            print(f"  {'+' if is_new else '='} {name} ({len(addons)} add-ons)")
        if dry_run:
            transaction.set_rollback(True)
            print('\nDry run: nothing was saved.')


if __name__ == '__main__':
    seed(dry_run='--dry-run' in sys.argv[1:])
