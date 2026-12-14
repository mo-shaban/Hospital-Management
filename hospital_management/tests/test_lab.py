from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import HospitalCommon


@tagged("post_install", "-at_install")
class TestLab(HospitalCommon):

    def _request(self, *tests):
        return self.env["hospital.lab.request"].create({
            "patient_id": self.patient.id,
            "doctor_id": self.doctor_a.id,
            "result_line_ids": [(0, 0, {"test_id": t.id}) for t in tests],
        })

    def test_flags(self):
        request = self._request(self.test_glucose, self.test_glucose, self.test_glucose, self.test_covid)
        low, normal, high, covid = request.result_line_ids
        low.result, normal.result, high.result, covid.result = "55", "90,5", "180", "Negative"
        self.assertEqual((low.flag, normal.flag, high.flag), ("low", "normal", "high"))
        self.assertFalse(covid.flag)
        self.assertEqual(request.abnormal_count, 2)
        self.assertEqual(self.test_glucose.normal_range, "70 - 100 mg/dL")
        self.assertEqual(self.test_covid.normal_range, "Negative")

    def test_validate(self):
        request = self._request(self.test_glucose)
        self.assertTrue(request.name.startswith("LAB/"))
        with self.assertRaises(UserError):
            request.action_validate()  # missing result
        request.action_collect()
        self.assertEqual(request.state, "collected")
        request.result_line_ids.result = "150"
        request.with_user(self.lab_user).action_validate()
        self.assertEqual(request.state, "done")
        self.assertEqual(request.technician_id, self.lab_user)
        activity = request.activity_ids
        self.assertEqual(activity.user_id, self.doctor_user_a)
        self.assertIn("Abnormal", activity.summary)
        with self.assertRaises(UserError):
            request.action_cancel()

    def test_collect_needs_tests(self):
        with self.assertRaises(UserError):
            self._request().action_collect()
