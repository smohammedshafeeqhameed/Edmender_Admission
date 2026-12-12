"""
Seed MES College of Engineering and Technology, Kunnukara.

Separate from MES T.O. Abdulla Memorial College (slug mes-kunnukara).

    python seed_mescet.py --dry-run   # show what would change, write nothing
    python seed_mescet.py             # apply

Safe to re-run; it only creates or updates, and never deletes.

The admission page picks each branch drawing from words in the course name
(Civil, Mechanical, Electronics, Data Science, Computer Science, Robotics).
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import College, Course

COURSES = [
    ('B.Tech Civil Engineering',
     'Structures, construction, water and transport: designing and building what a region runs on.'),
    ('B.Tech Mechanical Engineering',
     'Machines, materials, thermal systems and manufacturing, from design to working part.'),
    ('B.Tech Electronics and Communication Engineering',
     'Circuits, chips, signals and the systems that carry information.'),
    ('B.Tech Artificial Intelligence and Data Science',
     'Working with data and building models that learn from it.'),
    ('B.Tech Computer Science and Engineering',
     'Programming, algorithms, data structures and the systems software runs on.'),
    ('B.Tech Robotics and Artificial Intelligence',
     'Machines that sense, decide and move, combining mechanics, electronics and AI.'),
]

COLLEGE = {
    'name': 'MES College of Engineering and Technology, Kunnukara',
    'description': (
        'B.Tech engineering college on the banks of the Periyar, run by the Muslim Educational '
        'Society since 2011. College code MEE.'
    ),
    'theme_color': '#C23A4B',
    'logo_url': '/static/admission_system/images/logos/mescet_logo_crest.png',
    'affiliation': 'Affiliated to APJ Abdul Kalam Technological University',
    'address': 'Kunnukara P.O., Ernakulam District, Kerala - 683578',
    'phone': '+91 9447781611, +91 8089921675',
    'email': 'principal@mescet.ac.in',
    'website': 'https://www.mescet.ac.in',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug='mescet', defaults=COLLEGE)
        print(f"{'Created' if created else 'Updated'}: {college.name}")
        for name, description in COURSES:
            _, is_new = Course.objects.update_or_create(
                college=college, name=name, defaults={'description': description}
            )
            print(f"  {'+' if is_new else '='} {name}")
        if dry_run:
            transaction.set_rollback(True)
            print('\nDry run: nothing was saved.')


if __name__ == '__main__':
    seed(dry_run='--dry-run' in sys.argv[1:])
