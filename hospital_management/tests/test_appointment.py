from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged

from .common import HospitalCommon


@tagged("post_install", "-at_install")
class TestAppointment(HospitalCommon):

    def test_defaults_from_doctor(self):
        appointment = self.make_appointment()
        self.assertTrue(appointment.name.startswith("APT/"))
        self.assertEqual(appointment.department_id, self.department)
        self.assertEqual(appointment.fee, 300)
        self.assertEqual(appointment.duration, 0.5)
        self.assertEqual(appointment.stop, self.tomorrow_9 + timedelta(minutes=30))

    def test_doctor_double_booking(self):
        self.make_appointment()
        with self.assertRaises(ValidationError):
            self.make_appointment(patient=self.patient_2, start=self.tomorrow_9 + timedelta(minutes=15))
        # Right after the first one is fine.
        self.make_appointment(patient=self.patient_2, start=self.tomorrow_9 + timedelta(minutes=30))

    def test_patient_double_booking(self):
        self.make_appointment()
        with self.assertRaises(ValidationError):
            self.make_appointment(doctor=self.doctor_b, start=self.tomorrow_9 + timedelta(minutes=10))

    def test_cancelled_slot_is_free(self):
        first = self.make_appointment()
        first.action_cancel()
        second = self.make_appointment(patient=self.patient_2)
        self.assertEqual(second.state, "draft")
        with self.assertRaises(ValidationError):
            first.action_reset_draft()

    def test_workflow(self):
        appointment = self.make_appointment(start=fields.Datetime.now() + timedelta(hours=2))
        appointment.action_confirm()
        self.assertEqual(appointment.state, "confirmed")
        # Confirmation email posted in the chatter for the patient
        message = appointment.message_ids.filtered(lambda m: m.message_type == "comment")
        self.assertTrue(message)
        self.assertIn(self.patient.partner_id, message.partner_ids)

        appointment.action_check_in()
        self.assertEqual(appointment.state, "arrived")
        self.assertTrue(appointment.checkin_time)
        appointment.checkin_time = fields.Datetime.now() - timedelta(minutes=25)
        appointment.action_start_consultation()
        self.assertEqual(appointment.state, "in_consultation")
        self.assertGreaterEqual(appointment.waiting_minutes, 24)
        appointment.action_done()
        self.assertEqual(appointment.state, "done")
        self.assertTrue(appointment.done_time)
        with self.assertRaises(UserError):
            appointment.action_cancel()

    def test_done_directly_from_check_in(self):
        appointment = self.make_appointment()
        appointment.action_check_in()
        appointment.action_done()
        self.assertTrue(appointment.consultation_start)
        self.assertEqual(appointment.waiting_minutes, 0)

    def test_wrong_transition(self):
        appointment = self.make_appointment()
        with self.assertRaises(UserError):
            appointment.action_done()
        with self.assertRaises(UserError):
            appointment.action_reset_draft()

    def test_bmi(self):
        appointment = self.make_appointment(weight=80, height=180)
        self.assertAlmostEqual(appointment.bmi, 24.7, places=1)
        self.assertEqual(appointment.bmi_category, "normal")
        appointment.weight = 100
        self.assertEqual(appointment.bmi_category, "obese")
        appointment.height = 0
        self.assertFalse(appointment.bmi_category)

    def test_prescription(self):
        appointment = self.make_appointment()
        appointment.prescription_line_ids = [(0, 0, {"medicine_id": self.medicine.id, "dose": "1 tablet"})]
        line = appointment.prescription_line_ids
        self.assertEqual(line.patient_id, self.patient)
        self.assertEqual(line.doctor_id, self.doctor_a)
        self.assertEqual(self.patient.prescription_line_ids, line)
        self.assertEqual(self.medicine.display_name, "Testamol 500 mg")

    def test_follow_up(self):
        appointment = self.make_appointment(follow_up_date=fields.Date.today() + timedelta(days=30))
        action = appointment.action_create_follow_up()
        context = action["context"]
        self.assertEqual(context["default_follow_up_of_id"], appointment.id)
        self.assertEqual(context["default_appointment_type"], "follow_up")
        self.assertTrue(context["default_start"])

    def test_reminder_cron(self):
        soon = self.make_appointment(start=fields.Datetime.now() + timedelta(hours=5))
        later = self.make_appointment(patient=self.patient_2, start=fields.Datetime.now() + timedelta(days=3))
        (soon | later).action_confirm()
        self.env["hospital.appointment"]._cron_send_reminders()
        self.assertTrue(soon.reminder_sent)
        self.assertFalse(later.reminder_sent)
        # Moving the appointment re-arms the reminder.
        soon.start = fields.Datetime.now() + timedelta(days=2)
        self.assertFalse(soon.reminder_sent)

    def test_dashboard(self):
        appointment = self.make_appointment(start=fields.Datetime.now())
        appointment.action_check_in()
        data = self.env["hospital.appointment"].get_dashboard_data()
        self.assertGreaterEqual(data["kpi"]["today"], 1)
        self.assertGreaterEqual(data["kpi"]["waiting"], 1)
        self.assertIn(appointment.id, [a["id"] for a in data["schedule"]])
        self.assertIsNotNone(data["admitted"])
        self.assertIsNotNone(data["pending_labs"])
