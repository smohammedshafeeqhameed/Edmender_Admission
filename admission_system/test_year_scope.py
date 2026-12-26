"""
Every page that shows the Academic Year dropdown must only show records of the
selected year.

    python manage.py test admission_system
"""
import datetime
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import get_resolver, reverse
from django.utils import timezone

from .models import (
    AcademicYear, Application, CREProfile, ExecutiveProfile, FinanceProfile,
)
from .test_seats import PASSWORD, SeatTestCase
from .views import AcademicYearFilterMixin

class YearScopeTestCase(SeatTestCase):
    """One admitted, referred student per academic year, all in the same course."""

    def setUp(self):
        super().setUp()
        self.boss = User.objects.create_superuser('boss', 'boss@example.com', PASSWORD)
        self.finance = User.objects.create_user('fin', 'fin@example.com', PASSWORD)
        FinanceProfile.objects.create(user=self.finance)

        exec_user = User.objects.create_user('exec', 'exec@example.com', PASSWORD)
        exec_cre = CREProfile.objects.create(user=exec_user, is_approved=True)
        ExecutiveProfile.objects.create(cre_profile=exec_cre)
        self.executive = exec_user

        cre_user = User.objects.create_user('partner', 'partner@example.com', PASSWORD)
        self.cre = CREProfile.objects.create(user=cre_user, is_approved=True)
        self.cre.allocated_colleges.add(self.college)

        self.old = self.referred(self.last_year, 'Oldbatch')
        self.new = self.referred(self.this_year, 'Newbatch')

    def referred(self, year, name, incentive='Not Applied', amount=None):
        """An application admitted into `year`, at the given incentive stage."""
        app = self.make_application(referred_by=self.cre, payment_status='Success', amount_paid=1500)
        app.student.name = f'{name} Student'
        app.student.save(update_fields=['name'])
        self.applied_on(app, year.start_date + datetime.timedelta(days=30))
        self.assertTrue(app.admit(year, user=self.manager))
        if incentive != 'Not Applied':
            self.move_to(app, incentive, amount or Decimal('1000'))
        return app

    def move_to(self, app, status, amount=Decimal('1000')):
        now = timezone.now()
        fields = {'incentive_status': status, 'eligible_for_incentive': True,
                  'incentive_applied_at': now, 'incentive_amount': amount}
        if status != 'Pending':
            fields['incentive_reviewed_at'] = now
        if status in ('Approved', 'Settled'):
            fields['incentive_executive_reviewed_at'] = now
        if status == 'Settled':
            fields['incentive_settled_at'] = now
        Application.objects.filter(pk=app.pk).update(**fields)
        app.refresh_from_db()

    def get(self, user, name, year, *args, **params):
        self.client.force_login(user)
        response = self.client.get(reverse(name, args=args), {'academic_year': year.pk, **params})
        self.assertEqual(response.status_code, 200, name)
        return response

    def assert_only(self, response, expected, hidden, where):
        body = response.content.decode()
        for app in expected:
            self.assertIn(app.student.name, body, f'{where}: should list {app.student.name}')
        for app in hidden:
            self.assertNotIn(app.student.name, body, f'{where}: must not list {app.student.name}')


class IncentivePagesTests(YearScopeTestCase):
    """The reported bug: the same students under both academic years."""

    def assert_split(self, status, user, name, *args):
        self.move_to(self.old, status)
        self.move_to(self.new, status)
        self.assert_only(self.get(user, name, self.this_year, *args), [self.new], [self.old], f'{name} {status}')
        self.assert_only(self.get(user, name, self.last_year, *args), [self.old], [self.new], f'{name} {status}')

    def test_finance_incentive_desk_every_section(self):
        for status in ('Pending', 'Finance Approved', 'Approved', 'Settled', 'Rejected'):
            with self.subTest(status=status):
                self.assert_split(status, self.finance, 'finance_incentive_dashboard')

    def test_executive_incentive_cre_detail_every_section(self):
        for status in ('Finance Approved', 'Approved', 'Settled', 'Rejected'):
            with self.subTest(status=status):
                self.assert_split(status, self.executive, 'executive_incentive_cre_detail', self.cre.pk)

    def test_finance_cards_count_the_selected_year_only(self):
        self.move_to(self.old, 'Settled')
        self.move_to(self.new, 'Pending')
        context = self.get(self.finance, 'finance_incentive_dashboard', self.this_year).context
        self.assertEqual(context['pending_incentive_count'], 1)
        self.assertEqual(context['settled_incentive_count'], 0)
        context = self.get(self.finance, 'finance_incentive_dashboard', self.last_year).context
        self.assertEqual(context['pending_incentive_count'], 0)
        self.assertEqual(context['settled_incentive_count'], 1)

    def test_finance_cards_follow_the_college_filter(self):
        self.move_to(self.new, 'Settled')
        context = self.get(self.finance, 'finance_incentive_dashboard', self.this_year,
                           college=self.other_college.pk).context
        self.assertEqual(context['settled_incentive_count'], 0)

    def test_junk_college_parameter_is_404_not_500(self):
        for name in ('finance_incentive_dashboard', 'finance_dashboard'):
            self.client.force_login(self.finance)
            for junk in ('abc', '999999', '1' * 40):
                with self.subTest(name=name, junk=junk):
                    self.assertEqual(self.client.get(reverse(name), {'college': junk}).status_code, 404)

    def test_executive_desk_totals_follow_the_year(self):
        self.move_to(self.old, 'Finance Approved', Decimal('700'))
        self.move_to(self.new, 'Finance Approved', Decimal('900'))
        for year, total in ((self.last_year, 700), (self.this_year, 900)):
            context = self.get(self.executive, 'executive_incentive_dashboard', year).context
            self.assertEqual(context['awaiting_app_count'], 1)
            self.assertEqual(context['awaiting_total_amount'], total)
            [row] = context['cre_rows']
            self.assertEqual((row.awaiting_count, row.awaiting_total), (1, total))

    def test_requests_waiting_in_other_years_are_pointed_out(self):
        self.move_to(self.old, 'Pending')
        response = self.get(self.finance, 'finance_incentive_dashboard', self.this_year)
        self.assertEqual(response.context['other_year_waiting'], [(self.last_year, 1)])
        self.assertContains(response, f'?academic_year={self.last_year.pk}')
        self.assertEqual(
            self.get(self.finance, 'finance_incentive_dashboard', self.last_year).context['other_year_waiting'], [])

        self.move_to(self.old, 'Approved')  # ready to settle still needs Finance
        context = self.get(self.finance, 'finance_incentive_dashboard', self.this_year).context
        self.assertEqual(context['other_year_waiting'], [(self.last_year, 1)])

        self.move_to(self.old, 'Finance Approved')
        self.assertEqual(
            self.get(self.finance, 'finance_incentive_dashboard', self.this_year).context['other_year_waiting'], [])
        for name, args in (('executive_incentive_dashboard', ()),
                           ('executive_incentive_cre_detail', (self.cre.pk,)),
                           ('executive_dashboard', ())):
            with self.subTest(name=name):
                response = self.get(self.executive, name, self.this_year, *args)
                self.assertEqual(response.context['other_year_waiting'], [(self.last_year, 1)])
                self.assertContains(response, f'?academic_year={self.last_year.pk}')

    def test_executive_tile_matches_the_desk(self):
        self.move_to(self.old, 'Finance Approved')
        for year, expected in ((self.this_year, 0), (self.last_year, 1)):
            tile = self.get(self.executive, 'executive_dashboard', year).context
            desk = self.get(self.executive, 'executive_incentive_dashboard', year).context
            self.assertEqual(tile['awaiting_executive_incentive_count'], expected)
            self.assertEqual(desk['awaiting_app_count'], expected)


class ActivityFeedTests(YearScopeTestCase):
    def feed(self, year):
        return [item['text'] for item in
                self.get(self.executive, 'executive_dashboard', year).context['activity']]

    def test_feed_shows_the_selected_year_only(self):
        self.move_to(self.old, 'Pending')
        self.move_to(self.new, 'Pending')
        self.move_to(self.old, 'Finance Approved')
        self.move_to(self.new, 'Finance Approved')
        this_year, last_year = ' '.join(self.feed(self.this_year)), ' '.join(self.feed(self.last_year))
        self.assertIn('Newbatch', this_year)
        self.assertNotIn('Oldbatch', this_year)
        self.assertIn('Oldbatch', last_year)
        self.assertNotIn('Newbatch', last_year)

    def test_incentive_wording_matches_its_stage(self):
        expected = {
            'Finance Approved': 'Incentive approved by Finance for',
            'Approved': 'Incentive given final approval for',
            'Settled': 'Incentive paid for',
            'Rejected': 'Incentive rejected for',
        }
        for status, wording in expected.items():
            with self.subTest(status=status):
                self.move_to(self.new, status)
                [text] = [t for t in self.feed(self.this_year) if t.startswith('Incentive')]
                self.assertTrue(text.startswith(wording), text)

    def test_reset_incentive_is_not_reported_as_rejected(self):
        self.move_to(self.new, 'Finance Approved')
        self.assertTrue(self.new.unadmit(user=self.manager))
        self.assertFalse([t for t in self.feed(self.this_year) if t.startswith('Incentive')])


class EveryFilteredPageTests(YearScopeTestCase):
    """
    Walks the URLconf for views that mix in the year filter, so a new page
    cannot show the dropdown without being checked here.
    """

    def pages(self):
        course, college, cre = self.course.pk, self.college.pk, self.cre.pk
        return {
            'AdminDashboardView': (self.boss, 'admin_dashboard', ()),
            'AdminCREDetailView': (self.boss, 'admin_cre_detail', (cre,)),
            'AdminCollegeListView': (self.boss, 'admin_college_list', ()),
            'AdminCollegeDetailView': (self.boss, 'admin_college_detail', (college,)),
            'AdminCourseStudentListView': (self.boss, 'admin_course_student_list', (course,)),
            'AdminExportCSVView': (self.boss, 'admin_export_csv', ()),
            'FinanceDashboardView': (self.finance, 'finance_dashboard', ()),
            'FinanceIncentiveDashboardView': (self.finance, 'finance_incentive_dashboard', ()),
            'FinanceIncentiveStageView': (self.finance, 'finance_incentive_stage', ('new',)),
            'CampusManagerDashboardView': (self.manager, 'campus_manager_dashboard', ()),
            'CampusManagerExportCSVView': (self.manager, 'campus_manager_export_csv', ()),
            'CampusManagerCourseStudentListView': (self.manager, 'campus_manager_course_student_list', (course,)),
            'DashboardView': (self.cre.user, 'cre_dashboard', ()),
            'ExecutiveDashboardView': (self.executive, 'executive_dashboard', ()),
            'ExecutiveIncentiveDashboardView': (self.executive, 'executive_incentive_dashboard', ()),
            'ExecutiveIncentiveCREDetailView': (self.executive, 'executive_incentive_cre_detail', (cre,)),
        }

    def filtered_views(self):
        found = set()
        stack = list(get_resolver().url_patterns)
        while stack:
            pattern = stack.pop()
            stack.extend(getattr(pattern, 'url_patterns', []))
            view = getattr(getattr(pattern, 'callback', None), 'view_class', None)
            if view and issubclass(view, AcademicYearFilterMixin):
                found.add(view.__name__)
        return found

    def test_every_filtered_view_is_covered(self):
        self.assertEqual(self.filtered_views(), set(self.pages()))

    def test_no_page_leaks_a_student_from_another_year(self):
        # Each history/queue section must have something to leak.
        for app, year, tag in ((self.old, self.last_year, 'Oldbatch'), (self.new, self.this_year, 'Newbatch')):
            for status in ('Pending', 'Finance Approved', 'Approved', 'Settled', 'Rejected'):
                self.referred(year, f'{tag} {status}', incentive=status)
        for view, (user, name, args) in self.pages().items():
            for year, wrong in ((self.this_year, 'Oldbatch'), (self.last_year, 'Newbatch')):
                with self.subTest(view=view, year=year.name):
                    response = self.get(user, name, year, *args)
                    self.assertNotIn(wrong, response.content.decode())

    def test_single_record_page_has_no_year_dropdown(self):
        response = self.get(self.boss, 'admin_student_detail', self.this_year, self.old.pk)
        self.assertNotContains(response, 'academic-year-dropdown')
        self.assertContains(self.get(self.boss, 'admin_dashboard', self.this_year), 'academic-year-dropdown')

    def test_without_any_academic_year_everything_is_shown(self):
        Application.objects.update(admission_year=None, status='Pending')
        Application.objects.update(incentive_status='Pending')
        AcademicYear.objects.all().delete()
        self.client.force_login(self.finance)
        response = self.client.get(reverse('finance_incentive_dashboard'))
        self.assert_only(response, [self.old, self.new], [], 'no years configured')
        self.assertEqual(response.context['other_year_waiting'], [])


class DeletedReviewerTests(YearScopeTestCase):
    """Reviewer foreign keys are SET_NULL; the history must still render."""

    def test_history_renders_without_the_reviewer_account(self):
        self.move_to(self.new, 'Settled')  # no reviewed_by, as after deleting that user
        self.get(self.finance, 'finance_incentive_dashboard', self.this_year)
        self.get(self.executive, 'executive_incentive_cre_detail', self.this_year, self.cre.pk)
        self.get(self.executive, 'executive_dashboard', self.this_year)


class FinanceIncentiveDrillDownTests(YearScopeTestCase):
    """The Finance incentives dashboard must lead to full lists and to each claim."""

    def setUp(self):
        super().setUp()
        self.claims = {
            status: self.referred(self.this_year, f'Stage{status.replace(" ", "")}', incentive=status)
            for status in ('Pending', 'Finance Approved', 'Approved', 'Settled', 'Rejected')
        }

    def test_dashboard_tiles_and_names_link_to_the_new_pages(self):
        body = self.get(self.finance, 'finance_incentive_dashboard', self.this_year).content.decode()
        for slug in ('new', 'with-executive', 'ready-to-pay', 'settled'):
            self.assertIn(reverse('finance_incentive_stage', args=[slug]), body)
        for app in self.claims.values():
            self.assertIn(reverse('finance_incentive_detail', args=[app.pk]), body)

    def test_each_stage_lists_only_its_claims_for_the_selected_year(self):
        pages = {'new': 'Pending', 'with-executive': 'Finance Approved', 'ready-to-pay': 'Approved',
                 'settled': 'Settled', 'declined': 'Rejected'}
        for slug, status in pages.items():
            with self.subTest(stage=slug):
                response = self.get(self.finance, 'finance_incentive_stage', self.this_year, slug)
                self.assert_only(response, [self.claims[status]],
                                 [a for s, a in self.claims.items() if s != status] + [self.old], slug)

    def test_stage_list_is_paged_so_nothing_is_lost_and_can_be_searched(self):
        for i in range(55):
            self.referred(self.this_year, f'Bulk{i:02d}', incentive='Settled')
        first = self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled')
        self.assertEqual((first.context['page'].paginator.count, len(first.context['apps'])), (56, 25))
        last = self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled', page=3)
        self.assertEqual(len(last.context['apps']), 6)
        # a bad or out-of-range page number gives a real page instead of an error
        for bad in ('0', '-4', 'abc', '999', '9' * 40):
            self.assertEqual(self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled', page=bad).status_code, 200)
        seen = {a.pk for n in (1, 2, 3) for a in self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled', page=n).context['apps']}
        self.assertEqual(len(seen), 56)
        response = self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled', q='Bulk07')
        self.assertEqual([a.student.name for a in response.context['apps']], ['Bulk07 Student'])
        response = self.get(self.finance, 'finance_incentive_stage', self.this_year, 'settled', college=self.other_college.pk)
        self.assertEqual(len(response.context['apps']), 0)

    def test_bad_stage_or_college_is_a_404_not_a_crash(self):
        self.client.force_login(self.finance)
        self.assertEqual(self.client.get(reverse('finance_incentive_stage', args=['nope'])).status_code, 404)
        url = reverse('finance_incentive_stage', args=['new'])
        for bad in ('abc', '99999999', '9' * 40):
            self.assertEqual(self.client.get(url, {'college': bad}).status_code, 404, bad)

    def test_claim_page_shows_the_whole_record_for_every_stage(self):
        for status, app in self.claims.items():
            with self.subTest(status=status):
                body = self.get(self.finance, 'finance_incentive_detail', self.this_year, app.pk).content.decode()
                self.assertIn(app.student.name, body)
                self.assertIn(app.student.email, body)
                self.assertIn('partner', body)  # the referring partner's username
                self.assertIn(self.this_year.name, body)  # admitted into
                self.assertNotIn('academic-year-dropdown', body)

    def test_claim_page_timeline_matches_the_stage(self):
        def steps(status):
            response = self.get(self.finance, 'finance_incentive_detail', self.this_year, self.claims[status].pk)
            return [(s['label'], s['done']) for s in response.context['timeline']]
        self.assertIn(('Finance review', False), steps('Pending'))
        self.assertIn(('Approved by Finance', True), steps('Finance Approved'))
        self.assertIn(('Executive sign-off', False), steps('Finance Approved'))
        self.assertIn(('Paid and settled', False), steps('Approved'))
        self.assertIn(('Paid and settled', True), steps('Settled'))
        self.assertIn(('Declined by Finance', True), steps('Rejected'))

        exec_rejected = self.referred(self.this_year, 'ExecNo', incentive='Finance Approved')
        Application.objects.filter(pk=exec_rejected.pk).update(
            incentive_status='Rejected', incentive_executive_reviewed_at=timezone.now())
        response = self.get(self.finance, 'finance_incentive_detail', self.this_year, exec_rejected.pk)
        self.assertIn('Declined by the executive', [s['label'] for s in response.context['timeline']])

    def test_claim_page_survives_deleted_users_and_a_direct_application(self):
        app = self.claims['Settled']
        Application.objects.filter(pk=app.pk).update(
            incentive_reviewed_by=None, incentive_executive_reviewed_by=None, incentive_settled_by=None,
            referred_by=None)
        self.get(self.finance, 'finance_incentive_detail', self.this_year, app.pk)

    def test_an_application_without_a_claim_is_a_404(self):
        plain = self.referred(self.this_year, 'NoClaim')
        self.client.force_login(self.finance)
        self.assertEqual(self.client.get(reverse('finance_incentive_detail', args=[plain.pk])).status_code, 404)

    def test_only_finance_and_admins_can_open_these_pages(self):
        app = self.claims['Pending']
        urls = [reverse('finance_incentive_detail', args=[app.pk]), reverse('finance_incentive_stage', args=['new'])]
        self.client.logout()
        for url in urls:
            self.assertNotEqual(self.client.get(url).status_code, 200, url)
        for user in (self.manager, self.cre.user, self.executive):
            self.client.force_login(user)
            for url in urls:
                self.assertEqual(self.client.get(url).status_code, 403, f'{user.username} {url}')
        self.client.force_login(self.boss)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 200, url)


class PaymentVerificationTests(YearScopeTestCase):
    def setUp(self):
        super().setUp()
        self.app = self.make_application(payment_status='Pending Verification')
        self.client.force_login(self.finance)

    def post(self, action='approve', **data):
        response = self.client.post(reverse('finance_verify_payment'),
                                    {'app_id': self.app.pk, 'action': action, **data})
        self.app.refresh_from_db()
        return response

    def test_approve_records_amount_and_sends_one_receipt(self):
        with mock.patch('admission_system.utils.send_payment_slip_email', return_value=True) as send:
            self.assertRedirects(self.post(amount_paid='1250.5'), reverse('finance_dashboard'),
                                 fetch_redirect_response=False)
            self.post(amount_paid='9999')  # double click
        self.assertEqual((self.app.payment_status, self.app.amount_paid), ('Success', Decimal('1250.50')))
        send.assert_called_once()

    def test_a_stale_reject_cannot_overturn_an_approval(self):
        with mock.patch('admission_system.utils.send_payment_slip_email', return_value=True):
            self.post()
        self.post('reject')
        self.assertEqual((self.app.payment_status, self.app.amount_paid), ('Success', Decimal('1500')))

    def test_reject(self):
        self.post('reject')
        self.assertEqual(self.app.payment_status, 'Rejected')

    def test_bad_amount_changes_nothing(self):
        for raw in ('', 'abc', '-1', 'NaN', 'Infinity', '1e20', '100000000'):
            with self.subTest(raw=raw):
                self.assertEqual(self.post(amount_paid=raw).status_code, 302)
                self.assertEqual(self.app.payment_status, 'Pending Verification')

    def test_bad_id_or_action(self):
        url = reverse('finance_verify_payment')
        for app_id in ('', 'abc', '999999', '1' * 40):
            with self.subTest(app_id=app_id):
                self.assertEqual(self.client.post(url, {'app_id': app_id, 'action': 'approve'}).status_code, 404)
        self.post('delete')
        self.assertEqual(self.app.payment_status, 'Pending Verification')

    def test_only_finance_may_verify(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.post().status_code, 403)
        self.assertEqual(self.app.payment_status, 'Pending Verification')

    def test_payments_to_verify_in_other_years_are_pointed_out(self):
        self.applied_on(self.app, self.last_year.start_date)
        response = self.get(self.finance, 'finance_dashboard', self.this_year)
        self.assertEqual(response.context['other_year_waiting'], [(self.last_year, 1)])

    def test_finance_is_sent_back_to_where_they_were_but_never_off_site(self):
        here = reverse('finance_dashboard') + '?college=1&page=2&q=ab#queue'
        for target, expected in ((here, here), ('https://evil.example/x', reverse('finance_dashboard')),
                                 ('//evil.example/x', reverse('finance_dashboard')), ('javascript:alert(1)', reverse('finance_dashboard'))):
            with self.subTest(target=target):
                response = self.post('reject', next=target)
                self.assertRedirects(response, expected, fetch_redirect_response=False)
                Application.objects.filter(pk=self.app.pk).update(payment_status='Pending Verification')


class FeeQueueTests(YearScopeTestCase):
    """The Verification queue must stay usable and visible however many payments are waiting."""

    def setUp(self):
        super().setUp()
        for i in range(60):
            course = self.course if i % 3 else self.other_course
            app = self.make_application(course, payment_status='Pending Verification')
            app.student.name = f'Queue {i:02d}'
            app.student.phone = f'98{i:08d}'
            app.student.save(update_fields=['name', 'phone'])
            Application.objects.filter(pk=app.pk).update(
                applied_at=timezone.now() - datetime.timedelta(minutes=600 - i), transaction_id=f'UTR{i:04d}')

    def test_queue_is_paged_oldest_first_and_totals_cover_the_whole_year(self):
        response = self.get(self.finance, 'finance_dashboard', self.this_year)
        self.assertEqual(response.context['pending_count'], 60)
        self.assertEqual(len(response.context['pending_apps']), 25)
        self.assertEqual(response.context['pending_apps'][0].student.name, 'Queue 00')
        page3 = self.get(self.finance, 'finance_dashboard', self.this_year, page=3)
        self.assertEqual(len(page3.context['pending_apps']), 10)
        everything = {a.pk for n in (1, 2, 3) for a in self.get(self.finance, 'finance_dashboard', self.this_year, page=n).context['pending_apps']}
        self.assertEqual(len(everything), 60)
        for bad in ('0', 'abc', '999', '9' * 40):
            self.assertEqual(self.get(self.finance, 'finance_dashboard', self.this_year, page=bad).status_code, 200)

    def test_campus_cards_say_how_many_are_waiting_there(self):
        waiting = {row['college'].pk: row['waiting'] for row in self.get(self.finance, 'finance_dashboard', self.this_year).context['colleges_data']}
        self.assertEqual((waiting[self.other_college.pk], waiting[self.college.pk]), (20, 40))

    def test_campus_filter_and_search_narrow_the_queue(self):
        response = self.get(self.finance, 'finance_dashboard', self.this_year, college=self.other_college.pk)
        self.assertEqual(response.context['pending_count'], 20)
        self.assertEqual(response.context['year_waiting_count'], 60)
        response = self.get(self.finance, 'finance_dashboard', self.this_year, q='UTR0007')
        self.assertEqual([a.student.name for a in response.context['pending_apps']], ['Queue 07'])
        response = self.get(self.finance, 'finance_dashboard', self.this_year, q='9800000012')
        self.assertEqual([a.student.name for a in response.context['pending_apps']], ['Queue 12'])
        self.assertContains(self.get(self.finance, 'finance_dashboard', self.this_year, q='zzzz'), 'No payment matches')

    def test_the_queue_is_never_hidden_by_the_scroll_animation(self):
        # A 100-row table is taller than eight screens, so the old "show once 12% of it is
        # visible" rule never fired and the whole queue stayed invisible.
        body = self.get(self.finance, 'finance_dashboard', self.this_year).content.decode()
        self.assertNotIn('threshold: 0.12', body)
        self.assertIn("threshold: 0, rootMargin", body)


class IncentiveActionTests(YearScopeTestCase):
    def setUp(self):
        super().setUp()
        self.app = self.referred(self.this_year, 'Claim', incentive='Pending')
        Application.objects.filter(pk=self.app.pk).update(incentive_amount=None)
        self.client.force_login(self.finance)
        self.url = reverse('finance_incentive_action', args=[self.app.pk])

    def post(self, **data):
        response = self.client.post(self.url, data)
        self.app.refresh_from_db()
        return response

    def test_approve_records_the_amount_and_goes_to_the_executive(self):
        self.assertRedirects(self.post(action='approve', amount='1250.5'), reverse('finance_incentive_dashboard'),
                             fetch_redirect_response=False)
        self.assertEqual((self.app.incentive_status, self.app.incentive_amount, self.app.incentive_reviewed_by),
                         ('Finance Approved', Decimal('1250.50'), self.finance))

    def test_bad_amounts_change_nothing(self):
        for raw in ('', 'abc', '0', '-5', 'NaN', 'Infinity', '-Infinity', '1e20', '100000000'):
            with self.subTest(raw=raw):
                self.assertEqual(self.post(action='approve', amount=raw).status_code, 302)
                self.assertEqual((self.app.incentive_status, self.app.incentive_amount), ('Pending', None))

    def test_a_second_click_cannot_change_a_decision(self):
        self.post(action='approve', amount='500')
        self.post(action='approve', amount='9999')
        self.post(action='reject')
        self.assertEqual((self.app.incentive_status, self.app.incentive_amount), ('Finance Approved', Decimal('500.00')))

    def test_decline_and_unknown_action(self):
        self.post(action='frobnicate')
        self.assertEqual(self.app.incentive_status, 'Pending')
        self.post(action='reject')
        self.assertEqual(self.app.incentive_status, 'Rejected')

    def test_finance_returns_to_the_page_the_decision_was_made_on(self):
        stage = reverse('finance_incentive_stage', args=['new']) + '?college=1&page=2'
        self.assertRedirects(self.post(action='reject', next=stage), stage, fetch_redirect_response=False)

    def test_the_dashboard_and_the_new_claims_list_offer_the_buttons(self):
        for body in (self.get(self.finance, 'finance_incentive_dashboard', self.this_year).content.decode(),
                     self.get(self.finance, 'finance_incentive_stage', self.this_year, 'new').content.decode()):
            self.assertIn(self.url, body)
            self.assertIn('incentive_approve_modal', body)

    def test_dashboard_shows_a_preview_and_points_to_the_full_list(self):
        for i in range(12):
            self.referred(self.this_year, f'More{i:02d}', incentive='Pending')
        response = self.get(self.finance, 'finance_incentive_dashboard', self.this_year)
        self.assertEqual((len(response.context['pending_incentive_apps']), response.context['pending_incentive_count']), (10, 13))
        self.assertContains(response, 'Open all 13')
        self.assertContains(response, reverse('finance_incentive_stage', args=['new']))


class IncentiveSettleTests(YearScopeTestCase):
    def setUp(self):
        super().setUp()
        self.app = self.referred(self.this_year, 'Pay', incentive='Approved')
        self.client.force_login(self.finance)
        self.url = reverse('finance_incentive_settle', args=[self.app.pk])

    def post(self, upload=None, **data):
        if upload is not None:
            data['receipt'] = upload
        response = self.client.post(self.url, data)
        self.app.refresh_from_db()
        return response

    def test_a_pdf_receipt_settles_the_claim(self):
        with mock.patch('django.core.files.storage.FileSystemStorage.save', return_value='incentive/receipts/r.pdf'):
            self.post(SimpleUploadedFile('r.pdf', b'%PDF-1.4 x', content_type='application/pdf'))
        self.assertEqual((self.app.incentive_status, self.app.incentive_settled_by), ('Settled', self.finance))

    def test_wrong_type_missing_or_oversized_receipts_change_nothing(self):
        for upload in (None, SimpleUploadedFile('r.html', b'<script>1</script>'), SimpleUploadedFile('r.exe', b'MZ'),
                       SimpleUploadedFile('big.pdf', b'0' * (10 * 1024 * 1024 + 1))):
            with self.subTest(upload=getattr(upload, 'name', None)):
                self.assertEqual(self.post(upload).status_code, 302)
                self.assertEqual(self.app.incentive_status, 'Approved')

    def test_only_an_executive_approved_claim_can_be_settled(self):
        Application.objects.filter(pk=self.app.pk).update(incentive_status='Finance Approved')
        self.post(SimpleUploadedFile('r.pdf', b'%PDF-1.4 x'))
        self.assertEqual(self.app.incentive_status, 'Finance Approved')
