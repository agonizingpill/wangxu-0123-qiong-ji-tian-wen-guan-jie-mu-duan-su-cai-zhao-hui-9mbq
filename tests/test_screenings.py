"""Business and revision contract for 放映场次."""
from domain import screenings
from runtime.errors import BusinessError
from tests.support import BusinessCase


class ScreeningsTests(BusinessCase):
    kind = 'screenings'

    def test_seeded_record_applies_domain_rules(self):
        row = screenings.inspect(self.conn, {"ref": self.payload["ref"]}, "viewer")
        self.assertEqual(row["status"], "current")
        self.assertEqual(row["revision"], 1)
        for field, expected in {'rank': 1, 'score': 90}.items():
            self.assertEqual(row[field], expected, field)

    def test_dirty_input_domain_branch(self):
        with self.assertRaises(BusinessError) as failure:
            screenings.apply(self.conn, {**self.payload, **{'seats': 10}, "ref": "dirty"}, "operator")
        self.assertEqual(failure.exception.code, "domain_rejection")
        self.assertIsNone(screenings.current(self.conn, "dirty"))

    def test_rejects_field_of_wrong_type(self):
        payload = {**self.payload, "ref": "wrong-type", 'package_key': None}
        with self.assertRaises(BusinessError) as failure:
            screenings.apply(self.conn, payload, "operator")
        self.assertEqual(failure.exception.status, 400)
        self.assertIsNone(screenings.current(self.conn, "wrong-type"))

    def test_stale_editor_does_not_replace_current_revision(self):
        with self.assertRaises(BusinessError) as failure:
            screenings.apply(self.conn, self.payload, "operator")
        self.assertEqual(failure.exception.code, "stale_revision")
        self.assertEqual(screenings.current(self.conn, self.payload["ref"])["revision"], 1)

    def test_revision_chain_retains_source_and_paginates(self):
        ref = self.payload["ref"]
        row = screenings.apply(self.conn, {**self.payload, "expected_revision": 1, "source": "proof review"}, "operator")
        self.assertEqual((row["revision"], row["prior"], row["source"]), (2, 1, "proof review"))
        history = screenings.history(self.conn, {"ref": ref, "before_revision": 2, "limit": 1}, "operator")
        self.assertEqual([previous["revision"] for previous in history["revisions"]], [1])
        entries = screenings.available(self.conn, {"limit": 1}, "viewer")
        self.assertEqual(entries["after"], ref)
        self.assertFalse(screenings.available(self.conn, {"after": ref}, "viewer")["entries"])

    def test_withdrawal_closes_reference_and_erases_public_fields(self):
        ref = self.payload["ref"]
        result = screenings.withdraw(self.conn, {"ref": ref, "expected_revision": 1, "reason": "source withdrawn"}, "admin")
        self.assertEqual(result["revision"], 2)
        self.assertEqual(screenings.inspect(self.conn, {"ref": ref}, "viewer")["status"], "unavailable")
        self.assertEqual(screenings.available(self.conn, {}, "viewer")["entries"], [])
        with self.assertRaises(BusinessError) as failure:
            screenings.apply(self.conn, {**self.payload, "expected_revision": 2}, "operator")
        self.assertEqual(failure.exception.code, "withdrawn")

    def test_stale_parent_hides_derived_record(self):
        from domain import packages
        reference = self.payload['packages']
        packages.withdraw(self.conn, {"ref": reference, "expected_revision": 1, "reason": "field correction"}, "admin")
        inspected = screenings.inspect(self.conn, {"ref": self.payload["ref"]}, "viewer")
        self.assertEqual(inspected, {"ref": self.payload["ref"], "revision": 1, "status": "unavailable"})
        self.assertEqual(screenings.available(self.conn, {}, "viewer")["entries"], [])

    def test_live_domain_outcome(self):
        from domain import dome_recall

        result = dome_recall.recall(self.conn, {'words': '北辰', 'constellation': '北辰', 'showing': '2026-12-18', 'pixels': 2048, 'seats': 100}, "viewer")
        for field, expected in {'status': 'available'}.items():
            self.assertEqual(result[field], expected, field)

    def test_live_dirty_request(self):
        from domain import dome_recall

        result = dome_recall.recall(self.conn, {'words': '北辰', 'constellation': '北辰', 'showing': '2027-12-18', 'pixels': 2048, 'seats': 100}, "viewer")
        for field, expected in {'status': 'no_license_match', 'programs': []}.items():
            self.assertEqual(result[field], expected, field)

    def test_source_change_for_live_command(self):
        from domain import dome_recall
        from domain.seed import MODULES, samples

        first_name = next(iter(MODULES))
        source = MODULES[first_name]
        reference = samples()[first_name]["ref"]
        source.withdraw(self.conn, {"ref": reference, "expected_revision": 1, "reason": "retracted"}, "admin")
        result = dome_recall.recall(self.conn, {'words': '北辰', 'constellation': '北辰', 'showing': '2026-12-18', 'pixels': 2048, 'seats': 100}, "viewer")
        self.assertNotEqual(result, {'status': 'available'})
        self.assertNotEqual(result['status'], 'available')

    def test_recall_provides_both_routes_and_full_provenance(self):
        from domain.dome_recall import recall
        result = recall(self.conn, {'words': '北辰', 'constellation': '北辰', 'showing': '2026-12-18'}, 'viewer')
        asset, = result['programs']
        self.assertEqual(asset['package'], 'pack-1')
        self.assertEqual(asset['routes'], [1, 2])
        self.assertEqual(asset['revisions'], (1, 1, 1, 1))
        self.assertAlmostEqual(asset['weight'], 1.65 / 21, places=5)

    def test_expired_or_invalid_right_is_excluded_in_both_routes(self):
        from domain import rights
        from domain.dome_recall import recall
        body = {'words': '北辰', 'constellation': '北辰', 'showing': '2026-12-18'}
        rights.withdraw(self.conn, {'ref': 'right-sky', 'expected_revision': 1, 'reason': 'license stopped'}, 'admin')
        self.assertEqual(recall(self.conn, body, 'viewer')['programs'], [])
        self.assertEqual(screenings.inspect(self.conn, {'ref': 'screen-1'}, 'viewer')['status'], 'unavailable')
