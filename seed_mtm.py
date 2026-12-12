"""
Seed MTM College of Arts, Science and Commerce, Veliyancode.

    python seed_mtm.py --dry-run   # show what would change, write nothing
    python seed_mtm.py             # apply

Safe to re-run; it only creates or updates, and never deletes.
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import College, Course

# (course name, description) - from https://www.mtmcasc.ac.in/programmes
COURSES = [
    ('B.Com Honours (Computer Application)', 'Accounting and commerce with databases and e-commerce.'),
    ('B.Com Honours (Finance)', 'Financial management, banking, taxation and investment.'),
    ('B.Com Honours (Co-operation)', 'Commerce and accounting with co-operative management.'),
    ('BBA (Human Resource Management)', 'Business management and entrepreneurship with an HR focus.'),
    ('BBA (Finance)', 'Business management and leadership with a finance focus.'),
    ('BCA (Bachelor of Computer Applications)', 'Programming, databases, web, networks, cloud and cyber security.'),
    ('B.Sc. Computer Science', 'Programming, data structures, databases and networking.'),
    ('B.Sc. Artificial Intelligence', 'Machine learning, data science, computer vision and language processing.'),
    ('B.A. English', 'Literature and the contexts in which meaning is made.'),
    ('B.A. Sociology', 'Society, institutions, culture and social change.'),
]

COLLEGE = {
    'name': 'MTM College of Arts, Science and Commerce',
    'description': (
        'An arts, science and commerce college at Pazhanji, Veliyancode, affiliated to the '
        'University of Calicut and founded in 2014 by the Mammed Haji Educational & Charitable Trust.'
    ),
    'theme_color': '#26346F',
    'logo_url': '/static/admission_system/images/logos/mtm_logo_crest.png',
    'affiliation': 'Affiliated to the University of Calicut',
    'address': 'Pazhanji, Veliyancode, Malappuram, Kerala - 679579',
    'phone': '0494 2675400, 9048044159',
    'email': 'mtmcolleges@gmail.com',
    'website': 'https://www.mtmcasc.ac.in',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug='mtm', defaults=COLLEGE)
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
