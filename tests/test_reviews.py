"""盲评派片与席意见 · 穹集 · 天文馆节目段素材召回."""
import json
from domain import programs, rights, channels, packages, screenings
from domain import reviews
from runtime.errors import BusinessError
from tests.support import BusinessCase


class ReviewsTests(BusinessCase):
    kind = 'programs'

    def setUp(self):
        super().setUp()
        self.build_library()

    def build_library(self, east_count=90, west_count=1, extra=5):
        """Create a catalog shaped like the blind-review fixture.

        The search term 月海 matches the east and west episodes.  The east
        episode is listed under many packages so the head of the fused order
        repeats it; the west episode is listed once.  ``extra`` unrelated
        packages fill the rest of a 96 package library.
        """
        for name in ('moon-east', 'moon-west'):
            if programs.current(self.conn, name) is None:
                programs.apply(self.conn, {'ref': name, 'title': f'月海·{"东" if name.endswith("east") else "西"}篇',
                                           'duration': 40}, 'operator')
        for number in range(extra):
            reference = f'other-{number:03d}'
            if programs.current(self.conn, reference) is None:
                programs.apply(self.conn, {'ref': reference, 'title': f'星海·第{number}篇',
                                           'duration': 30}, 'operator')
        for reference in ('moon-east', 'moon-west'):
            if rights.current(self.conn, f'right-{reference}') is None:
                rights.apply(self.conn, {'ref': f'right-{reference}', 'program_key': reference,
                                         'holder': '星野社', 'expires': '2027-02-01', 'valid': True,
                                         'programs': reference}, 'operator')
        for number in range(extra):
            reference = f'other-{number:03d}'
            if rights.current(self.conn, f'right-{reference}') is None:
                rights.apply(self.conn, {'ref': f'right-{reference}', 'program_key': reference,
                                         'holder': '星野社', 'expires': '2027-02-01', 'valid': True,
                                         'programs': reference}, 'operator')
        for number in range(east_count):
            reference = f'pack-east-{number:03d}'
            if packages.current(self.conn, reference) is None:
                packages.apply(self.conn, {'ref': reference, 'program_key': 'moon-east',
                                           'right_key': 'right-moon-east', 'channel_key': 'dome-a',
                                           'rights': 'right-moon-east', 'channels': 'dome-a'}, 'operator')
        for number in range(west_count):
            reference = f'pack-west-{number:03d}'
            if packages.current(self.conn, reference) is None:
                packages.apply(self.conn, {'ref': reference, 'program_key': 'moon-west',
                                           'right_key': 'right-moon-west', 'channel_key': 'dome-a',
                                           'rights': 'right-moon-west', 'channels': 'dome-a'}, 'operator')
        for number in range(extra):
            reference = f'pack-other-{number:03d}'
            if packages.current(self.conn, reference) is None:
                packages.apply(self.conn, {'ref': reference, 'program_key': f'other-{number:03d}',
                                           'right_key': f'right-other-{number:03d}', 'channel_key': 'dome-a',
                                           'rights': f'right-other-{number:03d}', 'channels': 'dome-a'}, 'operator')
        for row in self.conn.execute('SELECT ref FROM packages_current'):
            reference = row['ref']
            if screenings.current(self.conn, f'screen-{reference}') is None:
                screenings.apply(self.conn, {'ref': f'screen-{reference}', 'package_key': reference,
                                             'start': '19:30', 'seats': 120, 'packages': reference}, 'operator')

    def open(self, reference='group-1', **overrides):
        body = {'ref': reference, 'words': '月海', 'showing': '2026-12-18'}
        body.update(overrides)
        return reviews.open(self.conn, body, 'operator')

    def test_same_layout_seats_east_and_west_two_seats_each(self):
        group = self.open()
        sides = {seat: value['side'] for seat, value in group['seats'].items()}
        self.assertEqual(sorted(sides), ['A1', 'A2', 'B1', 'B2'])
        self.assertEqual(sorted(sides.values()), ['east', 'east', 'west', 'west'])
        self.assertEqual(group['desks']['A']['mode'], 'same')
        self.assertEqual(group['desks']['A']['sides'], ['east', 'east'])
        self.assertEqual(group['desks']['B']['sides'], ['west', 'west'])
        self.assertEqual({value['title'] for value in group['seats'].values()}, {'月海·东篇', '月海·西篇'})

    def test_split_layout_each_desk_discusses_both_episodes(self):
        group = self.open(layout='split')
        self.assertEqual(group['desks']['A']['sides'], ['east', 'west'])
        self.assertEqual(group['desks']['B']['sides'], ['east', 'west'])
        self.assertEqual(group['seats']['A1']['title'], '月海·东篇')
        self.assertEqual(group['seats']['A2']['title'], '月海·西篇')

    def test_missing_either_episode_refuses_the_group(self):
        rights.withdraw(self.conn, {'ref': 'right-moon-west', 'expected_revision': 1,
                                    'reason': 'license stopped'}, 'admin')
        with self.assertRaises(BusinessError) as failure:
            self.open('group-missing')
        self.assertEqual(failure.exception.code, 'unlicensed')
        self.assertIsNone(reviews.current(self.conn, 'group-missing'))

    def test_losing_a_screening_right_closes_an_open_group(self):
        group = self.open()
        packages.withdraw(self.conn, {'ref': 'pack-west-000', 'expected_revision': 1,
                                      'reason': 'withdrawn'}, 'admin')
        self.assertEqual(reviews.inspect(self.conn, {'ref': group['ref']}, 'viewer')['status'],
                         'unavailable')

    def test_opinions_are_attributed_to_the_watched_episode_and_blank_when_missing(self):
        group = self.open()
        reviews.submit(self.conn, {'ref': group['ref'], 'opinions': [
            {'seat': 'A1', 'opinion': 'reel two splice is loose'},
            {'seat': 'B2', 'opinion': 'west ending holds'},
        ]}, 'viewer')
        report = reviews.report(self.conn, group['ref'])
        self.assertEqual(report['seats']['A1']['episode'], 'east')
        self.assertEqual(report['seats']['A1']['title'], '月海·东篇')
        self.assertEqual(report['seats']['A1']['opinion'], 'reel two splice is loose')
        self.assertEqual(report['seats']['A2']['episode'], 'east')
        self.assertIsNone(report['seats']['A2']['opinion'])
        self.assertEqual(report['seats']['B2']['title'], '月海·西篇')
        self.assertEqual(report['seats']['B2']['opinion'], 'west ending holds')

    def test_repeated_and_concurrent_submissions_count_once(self):
        group = self.open(layout='split')
        first = reviews.submit(self.conn, {'ref': group['ref'],
                                           'opinions': [{'seat': 'A1', 'opinion': 'first'}]}, 'viewer')
        reviews.submit(self.conn, {'ref': group['ref'],
                                   'opinions': [{'seat': 'A1', 'opinion': 'revised'}]}, 'viewer')
        self.assertEqual(reviews.report(self.conn, group['ref'])['seats']['A1']['opinion'], 'revised')
        reviews.submit(self.conn, {'ref': group['ref'],
                                   'opinions': [{'seat': 'B1', 'opinion': 'desk B'}]}, 'viewer')
        _, count = self.conn.execute('SELECT 1, COUNT(*) FROM review_opinions WHERE ref=?',
                                     (group['ref'],)).fetchone()
        self.assertEqual(count, 2)
        self.assertEqual(reviews.report(self.conn, group['ref'])['seats']['A1']['episode'], 'east')
        self.assertEqual(first['seats']['A1']['opinion'], 'first')

    def test_unknown_seat_is_rejected_without_recording(self):
        group = self.open()
        with self.assertRaises(BusinessError) as failure:
            reviews.submit(self.conn, {'ref': group['ref'],
                                       'opinions': [{'seat': 'C1', 'opinion': 'wrong desk'}]}, 'viewer')
        self.assertEqual(failure.exception.status, 400)
        self.assertEqual(reviews.report(self.conn, group['ref'])['seats']['A1']['opinion'], None)

    def test_opinions_withdraw_with_the_group(self):
        group = self.open()
        reviews.submit(self.conn, {'ref': group['ref'],
                                   'opinions': [{'seat': 'A1', 'opinion': 'kept'}]}, 'viewer')
        reviews.withdraw(self.conn, {'ref': group['ref'], 'expected_revision': 1,
                                     'reason': 'session ended'}, 'admin')
        with self.assertRaises(BusinessError) as failure:
            reviews.submit(self.conn, {'ref': group['ref'],
                                       'opinions': [{'seat': 'A1', 'opinion': 'late'}]}, 'viewer')
        self.assertEqual(failure.exception.code, 'unavailable')

    def test_replan_clears_previous_round_opinions(self):
        group = self.open()
        reviews.submit(self.conn, {'ref': group['ref'],
                                   'opinions': [{'seat': 'A1', 'opinion': 'round one'}]}, 'viewer')
        reviews.open(self.conn, {'ref': group['ref'], 'words': '月海', 'showing': '2026-12-18',
                                 'expected_revision': 1}, 'operator')
        self.assertIsNone(reviews.report(self.conn, group['ref'])['seats']['A1']['opinion'])

    def test_batch_open_is_fast_for_a_hundred_groups(self):
        import time
        start = time.perf_counter()
        result = reviews.open_many(self.conn, {'refs': [f'run-{number:03d}' for number in range(100)],
                                              'words': '月海', 'showing': '2026-12-18',
                                              'layout': 'split'}, 'operator')
        elapsed = (time.perf_counter() - start) * 1000
        self.assertEqual(result['count'], 100)
        self.assertLess(elapsed, 200)
        for group in result['groups']:
            self.assertEqual(sorted(value['side'] for value in group['seats'].values()),
                             ['east', 'east', 'west', 'west'])

    def test_individual_open_meets_single_request_latency(self):
        import time
        samples = []
        for number in range(100):
            start = time.perf_counter()
            self.open(f'latency-{number:03d}')
            samples.append((time.perf_counter() - start) * 1000)
        samples.sort()
        within = sum(1 for sample in samples if sample <= 12)
        self.assertGreaterEqual(within, 95)
