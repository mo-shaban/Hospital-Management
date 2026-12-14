from dateutil.relativedelta import relativedelta
from psycopg2 import IntegrityError

from odoo import fields
from odoo.tests import tagged
from odoo.tools import mute_logger

from .common import HospitalCommon


@tagged("post_install", "-at_install")
class TestPatient(HospitalCommon):

    def test_reference_and_contact(self):
        self.assertTrue(self.patient.ref.startswith("PAT"))
        self.assertNotEqual(self.patient.ref, self.patient_2.ref)
        self.assertEqual(self.patient.partner_id.name, "Test Patient")
        self.assertEqual(self.patient.partner_id.email, "patient@example.com")
        self.assertIn(self.patient.ref, self.patient.display_name)

    def test_name_sync_and_search(self):
        self.patient.name = "Renamed Patient"
        self.assertEqual(self.patient.partner_id.name, "Renamed Patient")
        found = self.env["hospital.patient"].name_search(self.patient.ref)
        self.assertEqual(found[0][0], self.patient.id)

    def test_age(self):
        today = fields.Date.today()
        self.patient.date_of_birth = today - relativedelta(years=40, days=3)
        self.assertEqual(self.patient.age, 40)
        self.assertIn("40", self.patient.age_display)
        self.patient.date_of_birth = today - relativedelta(months=5)
        self.assertEqual(self.patient.age, 0)
        self.assertIn("5", self.patient.age_display)

    def test_national_id_unique(self):
        self.patient.national_id = "123"
        with self.assertRaises(IntegrityError), mute_logger("odoo.sql_db"):
            self.patient_2.national_id = "123"
            self.patient_2.flush_recordset()

    def test_counts(self):
        self.make_appointment()
        self.assertEqual(self.patient.appointment_count, 1)
        self.assertEqual(self.patient_2.appointment_count, 0)
