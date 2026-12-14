from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, tagged

from .common import HospitalCommon


@tagged("post_install", "-at_install")
class TestAdmission(HospitalCommon):

    def _admit(self, patient=None, bed=None, **vals):
        admission = self.env["hospital.admission"].create({
            "patient_id": (patient or self.patient).id,
            "doctor_id": self.doctor_a.id,
            "bed_id": (bed or self.bed_1).id,
            **vals,
        })
        admission.action_admit()
        return admission

    def test_admit_and_discharge(self):
        admission = self._admit(admission_date=fields.Datetime.now() - timedelta(days=2, hours=3))
        self.assertTrue(admission.name.startswith("ADM/"))
        self.assertEqual(admission.state, "admitted")
        self.assertEqual(admission.ward_id, self.ward)
        self.assertEqual(admission.department_id, self.department)
        self.assertEqual(self.bed_1.state, "occupied")
        self.assertEqual(self.bed_1.current_patient_id, self.patient)
        self.assertTrue(self.patient.is_admitted)
        self.assertEqual(self.ward.occupied_bed_count, 1)
        self.assertEqual(self.ward.occupancy_rate, 50)
        self.assertEqual(admission.length_of_stay, 3)

        action = admission.action_discharge()
        wizard = Form(self.env[action["res_model"]].with_context(action["context"]))
        wizard.discharge_condition = "improved"
        wizard.discharge_summary = "All good"
        wizard.save().action_confirm()
        self.assertEqual(admission.state, "discharged")
        self.assertEqual(admission.discharge_condition, "improved")
        self.assertEqual(admission.discharge_summary, "All good")
        self.assertEqual(self.bed_1.state, "available")
        self.assertFalse(self.patient.is_admitted)
        with self.assertRaises(UserError):
            admission.unlink()

    def test_bed_already_occupied(self):
        self._admit()
        with self.assertRaises(ValidationError):
            self._admit(patient=self.patient_2)

    def test_patient_already_admitted(self):
        self._admit()
        with self.assertRaises(ValidationError):
            self._admit(bed=self.bed_2)

    def test_bed_out_of_service(self):
        self.bed_2.under_maintenance = True
        self.assertEqual(self.bed_2.state, "maintenance")
        with self.assertRaises(ValidationError):
            self._admit(bed=self.bed_2)

    def test_admit_needs_bed(self):
        admission = self.env["hospital.admission"].create({"patient_id": self.patient.id, "doctor_id": self.doctor_a.id})
        with self.assertRaises(ValidationError):
            admission.action_admit()

    def test_transfer_bed(self):
        admission = self._admit()
        admission.bed_id = self.bed_2
        self.assertEqual(self.bed_1.state, "available")
        self.assertEqual(self.bed_2.state, "occupied")

    def test_cancel(self):
        admission = self.env["hospital.admission"].create({
            "patient_id": self.patient.id, "doctor_id": self.doctor_a.id, "bed_id": self.bed_1.id,
        })
        admission.action_cancel()
        self.assertEqual(self.bed_1.state, "available")
        admission.unlink()
