"""
Seed Brindavan Group of Institutions, Yelahanka (Bengaluru).

    python seed_brindavan.py --dry-run   # show what would change, write nothing
    python seed_brindavan.py             # apply

Safe to re-run; it only creates or updates, and never deletes.

The admission page groups programmes by name prefix (PUC, Diploma, M.Tech,
MBA, MCA; everything else is undergraduate), so keep those prefixes.
"""
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'ams_project.settings')
django.setup()

from django.db import transaction

from admission_system.models import AddonCourse, College, Course

# (course name, description, specialisations)
COURSES = [
    ('PUC Science', 'Two-year pre-university course in the science stream.', []),
    ('PUC Commerce', 'Two-year pre-university course in the commerce stream.', []),
    ('Diploma in Computer Science Engineering', 'Practical training in programming, networks and systems.', []),
    ('Diploma in Electronics and Communication Engineering', 'Practical training in circuits and communication systems.', []),
    ('B.E. Computer Science and Engineering', 'Software, algorithms and computing systems.', []),
    ('B.E. Artificial Intelligence and Machine Learning', 'Building systems that learn from data.', []),
    ('B.E. Information Science and Engineering', 'How information is stored, secured and put to use.', []),
    ('B.E. Internet of Things (IoT)', 'Connected devices, sensors and the software behind them.', []),
    ('B.E. Electronics and Communication Engineering', 'Circuits, signals and communication systems.', []),
    ('B.E. Civil Engineering', 'Designing and building structures and infrastructure.', []),
    ('B.E. Mechanical Engineering', 'Machines, design, thermal systems and manufacturing.', []),
    ('BBA (Bachelor of Business Administration)', 'Management, marketing and how organisations are run.',
     ['Aviation Management', 'Logistics and Digital Marketing', 'Hospital Administration',
      'Aviation and Logistics', 'Business Analytics', 'Tourism and Hospitality Management']),
    ('B.Com (Bachelor of Commerce)', 'Accounting, finance, taxation and business law.',
     ['Logistics and Supply Chain Management', 'Banking', 'Logistics and Aviation',
      'Logistics and Digital Marketing', 'ACCA']),
    ('B.Sc. Computer Science', 'Computing theory and programming, built on mathematics.', []),
    ('BCA (Bachelor of Computer Applications)', 'Programming, databases and application development.',
     ['AI and Machine Learning', 'Cloud Computing, Ethical Hacking and Cyber Security',
      'AI and Data Science', 'AI, Cloud Computing and DevOps']),
    ('M.Tech Computer Science', 'Postgraduate study in advanced computing.', []),
    ('M.Tech Civil Engineering', 'Postgraduate study in civil engineering.', []),
    ('MBA (Master of Business Administration)', 'Postgraduate management degree.', []),
    ('MCA (Master of Computer Applications)', 'Postgraduate degree in software and applications.', []),
]

COLLEGE = {
    'name': 'Brindavan Group of Institutions',
    'description': (
        'PUC, diploma, undergraduate and postgraduate programmes on one campus at '
        'Yelahanka, Bengaluru, including Brindavan College of Engineering.'
    ),
    'theme_color': '#2F4B90',
    'logo_url': '/static/admission_system/images/logos/brindavan_logo_crest.png',
    'affiliation': 'Affiliated to VTU and Bengaluru City University',
    'address': 'Dwarakanagar, Bagalur Main Road, Yelahanka, Bengaluru, Karnataka - 560063',
    'phone': '+91 9606487201, +91 9606487220',
    'email': 'admissions@brindavancollege.com',
    'website': 'https://brindavancollege.edu.in',
}


def seed(dry_run=False):
    with transaction.atomic():
        college, created = College.objects.update_or_create(slug='brindavan', defaults=COLLEGE)
        print(f"{'Created' if created else 'Updated'}: {college.name}")
        for name, description, specialisations in COURSES:
            course, is_new = Course.objects.update_or_create(
                college=college, name=name, defaults={'description': description}
            )
            for specialisation in specialisations:
                AddonCourse.objects.get_or_create(course=course, name=specialisation)
            print(f"  {'+' if is_new else '='} {name} ({len(specialisations)} specialisations)")
        if dry_run:
            transaction.set_rollback(True)
            print('\nDry run: nothing was saved.')


if __name__ == '__main__':
    seed(dry_run='--dry-run' in sys.argv[1:])
