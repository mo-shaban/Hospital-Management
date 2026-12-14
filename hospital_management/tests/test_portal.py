from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestPortal(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.portal_user = new_test_user(cls.env, "hm_portal", groups="base.group_portal", tz="UTC")
        cls.doctor = cls.env["hospital.doctor"].create({"name": "Dr. Portal", "slot_duration": 0.5})
        Patient = cls.env["hospital.patient"]
        cls.own_patient = Patient.create({"name": "Portal Patient", "partner_id": cls.portal_user.partner_id.id})
        cls.other_patient = Patient.create({"name": "Someone Else"})
        Appointment = cls.env["hospital.appointment"]
        start = fields.Datetime.now() - timedelta(days=3)
        cls.own_appt = Appointment.create({
            "patient_id": cls.own_patient.id, "doctor_id": cls.doctor.id, "start": start, "state": "done",
            "diagnosis": "Common cold",
            "prescription_line_ids": [(0, 0, {
                "medicine_id": cls.env["hospital.medicine"].create({"name": "PortalMed"}).id,
            })],
        })
        cls.other_appt = Appointment.create({
            "patient_id": cls.other_patient.id, "doctor_id": cls.doctor.id,
            "start": start + timedelta(hours=2), "state": "done", "diagnosis": "Private diagnosis",
        })

    def test_portal_lists_only_own(self):
        self.authenticate("hm_portal", "hm_portal")
        page = self.url_open("/my/appointments").text
        self.assertIn(self.own_appt.name, page)
        self.assertNotIn(self.other_appt.name, page)
        detail = self.url_open(f"/my/appointments/{self.own_appt.id}").text
        self.assertIn("Common cold", detail)
        self.assertIn("PortalMed", detail)
        res = self.url_open(f"/my/appointments/{self.other_appt.id}", allow_redirects=False)
        self.assertIn(res.status_code, (301, 302, 303))

    def test_prescription_download(self):
        self.authenticate("hm_portal", "hm_portal")
        res = self.url_open(f"/my/appointments/{self.own_appt.id}/prescription")
        self.assertEqual(res.status_code, 200)
        self.assertIn("PortalMed", res.text)
        res = self.url_open(f"/my/appointments/{self.other_appt.id}/prescription")
        self.assertEqual(res.status_code, 404)

    def _book(self, **data):
        form = self.url_open("/my/appointments/book").text
        token = form.partition('name="csrf_token" value="')[2].partition('"')[0]
        return self.url_open("/my/appointments/book", data={"csrf_token": token, **data})

    def test_booking(self):
        self.authenticate("hm_portal", "hm_portal")
        day = (fields.Date.today() + timedelta(days=5)).isoformat()
        res = self._book(doctor_id=str(self.doctor.id), date=day, time="10:00", reason="Check-up")
        self.assertEqual(res.status_code, 200)
        booked = self.env["hospital.appointment"].search([("patient_id", "=", self.own_patient.id), ("state", "=", "draft")])
        self.assertEqual(len(booked), 1)
        self.assertEqual(booked.reason, "Check-up")
        self.assertEqual(fields.Datetime.to_string(booked.start), f"{day} 10:00:00")

        # Same slot again: refused with a message
        res = self._book(doctor_id=str(self.doctor.id), date=day, time="10:15")
        self.assertIn("not available", res.text)
        # Past date refused
        res = self._book(doctor_id=str(self.doctor.id), date="2020-01-01", time="10:00")
        self.assertIn("future", res.text)
        self.assertEqual(self.env["hospital.appointment"].search_count([("patient_id", "=", self.own_patient.id)]), 2)

    def test_booking_creates_patient(self):
        user = new_test_user(self.env, "hm_portal_new", groups="base.group_portal")
        self.authenticate("hm_portal_new", "hm_portal_new")
        day = (fields.Date.today() + timedelta(days=6)).isoformat()
        self._book(doctor_id=str(self.doctor.id), date=day, time="11:00")
        patient = self.env["hospital.patient"].search([("partner_id", "=", user.partner_id.id)])
        self.assertEqual(len(patient), 1)
        self.assertEqual(patient.appointment_count, 1)
