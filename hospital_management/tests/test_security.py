from odoo.exceptions import AccessError
from odoo.tests import tagged

from .common import HospitalCommon


@tagged("post_install", "-at_install")
class TestSecurity(HospitalCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.appt_a = cls.make_appointment(diagnosis="Secret A")
        cls.appt_a.prescription_line_ids = [(0, 0, {"medicine_id": cls.medicine.id})]
        cls.appt_b = cls.make_appointment(doctor=cls.doctor_b, patient=cls.patient_2)
        cls.lab_a = cls.env["hospital.lab.request"].create({
            "patient_id": cls.patient.id, "doctor_id": cls.doctor_a.id,
            "result_line_ids": [(0, 0, {"test_id": cls.test_glucose.id})],
        })

    def test_doctor_sees_own_appointments(self):
        Appointment = self.env["hospital.appointment"].with_user(self.doctor_user_a)
        self.assertEqual(Appointment.search([]), self.appt_a)
        with self.assertRaises(AccessError):
            self.appt_b.with_user(self.doctor_user_a).read(["name"])
        self.assertEqual(self.appt_a.with_user(self.doctor_user_a).diagnosis, "Secret A")
        lines = self.env["hospital.prescription.line"].with_user(self.doctor_user_b).search([])
        self.assertFalse(lines)
        self.assertFalse(self.env["hospital.lab.request"].with_user(self.doctor_user_b).search([]))

    def test_receptionist_no_clinical_data(self):
        appt = self.appt_a.with_user(self.receptionist)
        self.assertEqual(appt.patient_id, self.patient)
        ids = (self.appt_a | self.appt_b).ids
        self.assertEqual(len(self.env["hospital.appointment"].with_user(self.receptionist).search([("id", "in", ids)])), 2)
        with self.assertRaises(AccessError):
            appt.read(["diagnosis"])
        with self.assertRaises(AccessError):
            self.env["hospital.prescription.line"].with_user(self.receptionist).search([])
        with self.assertRaises(AccessError):
            self.env["hospital.lab.request"].with_user(self.receptionist).search([])
        fields = self.env["hospital.appointment"].with_user(self.receptionist).fields_get()
        self.assertNotIn("diagnosis", fields)
        self.assertIn("temperature", fields)
        # Receptionists can still schedule and record vital signs.
        appt.write({"temperature": 38.2})
        appt.action_confirm()

    def test_lab_technician(self):
        lab = self.lab_a.with_user(self.lab_user)
        lab.result_line_ids.result = "99"
        with self.assertRaises(AccessError):
            self.env["hospital.appointment"].with_user(self.lab_user).create({
                "patient_id": self.patient.id, "doctor_id": self.doctor_a.id,
            })
        with self.assertRaises(AccessError):
            self.appt_a.with_user(self.lab_user).read(["diagnosis"])

    def test_manager_sees_everything(self):
        Appointment = self.env["hospital.appointment"].with_user(self.manager)
        self.assertEqual(len(Appointment.search([("id", "in", (self.appt_a | self.appt_b).ids)])), 2)
        self.assertEqual(self.appt_a.with_user(self.manager).diagnosis, "Secret A")

    def test_dashboard_per_role(self):
        Appointment = self.env["hospital.appointment"]
        for user in (self.receptionist, self.doctor_user_a, self.lab_user, self.manager):
            data = Appointment.with_user(user).get_dashboard_data()
            self.assertIn("kpi", data)
        self.assertIsNone(Appointment.with_user(self.receptionist).get_dashboard_data()["pending_labs"])
        self.assertIsNotNone(Appointment.with_user(self.lab_user).get_dashboard_data()["pending_labs"])
