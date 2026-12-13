"""
Seed KMM College of Arts and Science, Thrikkakara (Kochi).

    python seed_kmm.py --dry-run   # show what would change, write nothing
    python seed_kmm.py             # apply

Safe to re-run; it only creates or updates, and never deletes.
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import AddonCourse, College, Course

AI_DS = 'Artificial Intelligence and Data Science'
CYBER = 'Cyber Security, Cloud Computing and Ethical Hacking'
AVIATION = 'Aviation and Airport Management'
LOGISTICS = 'Logistics, Supply Chain and Air Cargo Management'
STARTUP = 'Entrepreneurship and Startup'

# (course name, description, add-on courses)
COURSES = [
    ('BBA', 'Bachelor of Business Administration: management, marketing and how organisations run.',
     [AVIATION, LOGISTICS, STARTUP]),
    ('BCA', 'Bachelor of Computer Applications: programming, databases and software.',
     [AI_DS, CYBER]),
    ('B.Com', 'Bachelor of Commerce: accounting, finance, taxation and business law.',
     [AVIATION, AI_DS, CYBER, LOGISTICS, STARTUP, 'ACCA', 'CMA (USA)']),
    ('B.Sc. Computer Science', 'Computing theory and programming, built on mathematics.',
     [AI_DS, CYBER]),
    ('B.Sc. Cyber Forensics', 'Investigating digital evidence and securing systems.',
     [AI_DS, CYBER]),
]

COLLEGE = {
    'name': 'KMM College of Arts and Science',
    'description': (
        'A self-financing arts and science college at Thrikkakara, Kochi, affiliated to '
        'Mahatma Gandhi University and part of the Jai Bharath Educational Foundation.'
    ),
    'theme_color': '#18213B',
    'logo_url': '/static/admission_system/images/logos/kmm_logo_crest.png',
    'affiliation': 'Affiliated to Mahatma Gandhi University, Kottayam',
    'address': 'Thrikkakara, Kochi, Ernakulam, Kerala - 682021',
    'phone': '9400939888, 9037002130, 0484-2577567',
    'email': 'kmmcollege.artsandscience@gmail.com',
    'website': 'https://www.kmmcollege.edu.in',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug='kmm', defaults=COLLEGE)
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
