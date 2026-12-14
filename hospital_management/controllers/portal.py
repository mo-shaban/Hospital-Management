from datetime import datetime

import pytz

from odoo import _, fields, http
from odoo.exceptions import ValidationError
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

MAX_PENDING_REQUESTS = 3


class HospitalPortal(CustomerPortal):
    """Patients follow their own appointments, prescriptions and lab results.

    Portal users have no access rights on hospital models: records are read with
    sudo(), always filtered first on the patient linked to the logged-in contact.
    Only the exact contact of the patient is matched (not the parent company), so an
    employer never sees the medical records of its employees.
    """

    # ------------------------------------------------------------------ helpers

    def _get_patients(self):
        partner = request.env.user.partner_id
        return request.env["hospital.patient"].sudo().search([("partner_id", "=", partner.id)])

    def _appointments_domain(self):
        return [("patient_id", "in", self._get_patients().ids)]

    def _lab_domain(self):
        return [("patient_id", "in", self._get_patients().ids), ("state", "=", "done")]

    def _get_appointment(self, appointment_id):
        return request.env["hospital.appointment"].sudo().search(
            [("id", "=", appointment_id), *self._appointments_domain()], limit=1,
        )

    def _report_response(self, report_ref, record, filename):
        content, report_type = request.env["ir.actions.report"].sudo()._render_qweb_pdf(report_ref, record.ids)
        mimetype = "application/pdf" if report_type == "pdf" else "text/html"
        return request.make_response(content, headers=[
            ("Content-Type", mimetype),
            ("Content-Length", len(content)),
            ("Content-Disposition", f'inline; filename="{filename}.{report_type}"'),
        ])

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if "hospital_appointment_count" in counters:
            values["hospital_appointment_count"] = (
                request.env["hospital.appointment"].sudo().search_count(self._appointments_domain())
            )
        if "hospital_lab_count" in counters:
            values["hospital_lab_count"] = request.env["hospital.lab.request"].sudo().search_count(self._lab_domain())
        return values

    # ------------------------------------------------------------------ appointments

    @http.route("/my/appointments", type="http", auth="user", website=True)
    def portal_my_appointments(self, **kw):
        appointments = request.env["hospital.appointment"].sudo().search(self._appointments_domain())
        now = fields.Datetime.now()
        values = self._prepare_portal_layout_values()
        values.update({
            "upcoming": appointments.filtered(lambda a: a.start >= now and a.state in ("draft", "confirmed")),
            "past": appointments.filtered(lambda a: not (a.start >= now and a.state in ("draft", "confirmed"))),
            "page_name": "hospital_appointments",
        })
        return request.render("hospital_management.portal_my_appointments", values)

    @http.route("/my/appointments/<int:appointment_id>", type="http", auth="user", website=True)
    def portal_my_appointment(self, appointment_id, booked=None, **kw):
        appointment = self._get_appointment(appointment_id)
        if not appointment:
            return request.redirect("/my/appointments")
        values = self._prepare_portal_layout_values()
        values.update({
            "appointment": appointment,
            "labs": appointment.lab_request_ids.filtered(lambda r: r.state == "done"),
            "booked": booked,
            "page_name": "hospital_appointment",
        })
        return request.render("hospital_management.portal_my_appointment", values)

    @http.route("/my/appointments/<int:appointment_id>/prescription", type="http", auth="user", website=True)
    def portal_prescription(self, appointment_id, **kw):
        appointment = self._get_appointment(appointment_id)
        if not appointment or appointment.state != "done" or not appointment.prescription_line_ids:
            raise request.not_found()
        return self._report_response(
            "hospital_management.action_report_prescription", appointment, f"Prescription-{appointment.name}",
        )

    # ------------------------------------------------------------------ booking

    def _booking_values(self, error=None, form=None):
        doctors = request.env["hospital.doctor"].sudo().search([("bookable_online", "=", True)])
        values = self._prepare_portal_layout_values()
        values.update({
            "doctors": doctors,
            "error": error,
            "form": form or {},
            "min_date": fields.Date.to_string(fields.Date.context_today(request.env.user)),
            "page_name": "hospital_booking",
        })
        return values

    @http.route("/my/appointments/book", type="http", auth="user", methods=["GET"], website=True)
    def portal_book_form(self, doctor_id=None, **kw):
        return request.render(
            "hospital_management.portal_book_appointment", self._booking_values(form={"doctor_id": doctor_id}),
        )

    @http.route("/my/appointments/book", type="http", auth="user", methods=["POST"], website=True)
    def portal_book_submit(self, doctor_id=None, date=None, time=None, reason=None, **kw):
        form = {"doctor_id": doctor_id, "date": date, "time": time, "reason": reason}

        def fail(message):
            return request.render("hospital_management.portal_book_appointment", self._booking_values(message, form))

        doctor = request.env["hospital.doctor"].sudo().browse(int(doctor_id)).exists() if (doctor_id or "").isdigit() else None
        if not doctor or not doctor.bookable_online or not doctor.active:
            return fail(_("Please choose a doctor."))
        try:
            local = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        except (TypeError, ValueError):
            return fail(_("Please choose a valid date and time."))
        tz_name = request.env.user.tz or request.httprequest.cookies.get("tz") or "UTC"
        try:
            tz = pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            tz = pytz.utc
        start = tz.localize(local).astimezone(pytz.utc).replace(tzinfo=None)
        if start <= fields.Datetime.now():
            return fail(_("Please choose a date and time in the future."))

        partner = request.env.user.partner_id
        Patient = request.env["hospital.patient"].sudo()
        patient = self._get_patients()[:1] or Patient.create({"name": partner.name, "partner_id": partner.id})
        Appointment = request.env["hospital.appointment"].sudo()
        pending = Appointment.search_count([("patient_id", "=", patient.id), ("state", "=", "draft")])
        if pending >= MAX_PENDING_REQUESTS:
            return fail(_("You already have %s requests waiting for confirmation.", pending))
        try:
            with request.env.cr.savepoint():
                appointment = Appointment.create({
                    "patient_id": patient.id,
                    "doctor_id": doctor.id,
                    "start": start,
                    "reason": (reason or "").strip()[:200] or False,
                    "state": "draft",
                })
        except ValidationError:
            return fail(_("This time is not available. Please choose another time."))
        appointment.message_post(
            body=_("Appointment requested from the patient portal."), author_id=partner.id,
            message_type="comment", subtype_xmlid="mail.mt_note",
        )
        return request.redirect(f"/my/appointments/{appointment.id}?booked=1")

    # ------------------------------------------------------------------ lab results

    @http.route("/my/lab-results", type="http", auth="user", website=True)
    def portal_my_lab_results(self, **kw):
        values = self._prepare_portal_layout_values()
        values.update({
            "lab_requests": request.env["hospital.lab.request"].sudo().search(self._lab_domain()),
            "page_name": "hospital_labs",
        })
        return request.render("hospital_management.portal_my_lab_results", values)

    @http.route("/my/lab-results/<int:request_id>/report", type="http", auth="user", website=True)
    def portal_lab_report(self, request_id, **kw):
        lab = request.env["hospital.lab.request"].sudo().search([("id", "=", request_id), *self._lab_domain()], limit=1)
        if not lab:
            raise request.not_found()
        return self._report_response("hospital_management.action_report_lab", lab, f"Lab-{lab.name}")
