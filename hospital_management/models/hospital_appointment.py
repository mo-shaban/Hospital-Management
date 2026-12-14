from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools import format_datetime

DOCTOR = "hospital_management.group_hospital_doctor"
DOCTOR_LAB = "hospital_management.group_hospital_doctor,hospital_management.group_hospital_lab"

STATES = [
    ("draft", "Requested"),
    ("confirmed", "Confirmed"),
    ("arrived", "Checked In"),
    ("in_consultation", "In Consultation"),
    ("done", "Done"),
    ("cancelled", "Cancelled"),
    ("no_show", "No Show"),
]
INACTIVE_STATES = ("cancelled", "no_show")


class HospitalAppointment(models.Model):
    _name = "hospital.appointment"
    _description = "Appointment"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start desc, id desc"

    name = fields.Char(string="Reference", readonly=True, copy=False, default=lambda self: _("New"))
    patient_id = fields.Many2one("hospital.patient", required=True, tracking=True, index=True)
    doctor_id = fields.Many2one("hospital.doctor", required=True, tracking=True, index=True)
    department_id = fields.Many2one(
        "hospital.department", compute="_compute_department_id", store=True, readonly=False,
    )
    specialty_id = fields.Many2one(related="doctor_id.specialty_id")
    start = fields.Datetime(string="Date", required=True, tracking=True, default=fields.Datetime.now, index=True)
    duration = fields.Float(compute="_compute_duration", store=True, readonly=False)
    stop = fields.Datetime(string="End", compute="_compute_stop", store=True)
    appointment_type = fields.Selection([
        ("consultation", "Consultation"),
        ("follow_up", "Follow-up"),
        ("check_up", "Check-up"),
        ("emergency", "Emergency"),
    ], string="Type", default="consultation", required=True)
    priority = fields.Selection([("0", "Normal"), ("1", "Urgent")], default="0")
    reason = fields.Char(string="Reason for Visit")
    state = fields.Selection(STATES, default="draft", required=True, tracking=True, group_expand=True)
    currency_id = fields.Many2one(related="doctor_id.currency_id")
    fee = fields.Monetary(
        string="Consultation Fee", compute="_compute_fee", store=True, readonly=False,
        currency_field="currency_id",
    )
    follow_up_of_id = fields.Many2one("hospital.appointment", string="Follow-up Of", copy=False)
    follow_up_date = fields.Date(string="Next Visit")
    reminder_sent = fields.Boolean(copy=False)

    # Queue timestamps
    checkin_time = fields.Datetime(string="Checked In At", readonly=True, copy=False)
    consultation_start = fields.Datetime(string="Consultation Started", readonly=True, copy=False)
    done_time = fields.Datetime(string="Finished At", readonly=True, copy=False)
    waiting_minutes = fields.Integer(
        string="Waiting Time (min)", compute="_compute_waiting_minutes", store=True, aggregator="avg",
    )

    # Patient summary shown to the care team
    patient_ref = fields.Char(related="patient_id.ref", string="Patient ID")
    patient_age = fields.Char(related="patient_id.age_display", string="Age")
    patient_gender = fields.Selection(related="patient_id.gender", string="Gender")
    patient_blood_type = fields.Selection(related="patient_id.blood_type", string="Blood Type")
    patient_phone = fields.Char(related="patient_id.phone", string="Phone")
    patient_allergy_ids = fields.Many2many(related="patient_id.allergy_ids", string="Allergies")
    patient_chronic_disease_ids = fields.Many2many(
        related="patient_id.chronic_disease_ids", string="Chronic Diseases",
    )

    # Vital signs (recorded by the nurse or the doctor)
    temperature = fields.Float(string="Temperature (°C)", digits=(4, 1))
    bp_systolic = fields.Integer(string="BP Systolic (mmHg)")
    bp_diastolic = fields.Integer(string="BP Diastolic (mmHg)")
    pulse = fields.Integer(string="Pulse (bpm)")
    respiratory_rate = fields.Integer(string="Respiratory Rate (/min)")
    spo2 = fields.Integer(string="SpO2 (%)")
    weight = fields.Float(string="Weight (kg)", digits=(5, 1))
    height = fields.Float(string="Height (cm)", digits=(5, 1))
    bmi = fields.Float(string="BMI", compute="_compute_bmi", store=True, digits=(4, 1))
    bmi_category = fields.Selection([
        ("under", "Underweight"), ("normal", "Normal"), ("over", "Overweight"), ("obese", "Obese"),
    ], string="BMI Category", compute="_compute_bmi", store=True)

    # Clinical notes: doctors only
    chief_complaint = fields.Text(string="Chief Complaint", groups=DOCTOR)
    examination = fields.Text(string="Examination Findings", groups=DOCTOR)
    diagnosis = fields.Text(groups=DOCTOR)
    treatment_plan = fields.Text(string="Treatment Plan", groups=DOCTOR)
    prescription_line_ids = fields.One2many(
        "hospital.prescription.line", "appointment_id", string="Prescription", copy=False, groups=DOCTOR,
    )
    lab_request_ids = fields.One2many(
        "hospital.lab.request", "appointment_id", string="Lab Requests", copy=False, groups=DOCTOR_LAB,
    )
    lab_request_count = fields.Integer(compute="_compute_lab_request_count", groups=DOCTOR_LAB)

    _sql_constraints = [
        ("duration_positive", "CHECK(duration > 0)", "The duration of an appointment must be positive."),
    ]

    # ------------------------------------------------------------------ computes

    @api.depends("doctor_id")
    def _compute_department_id(self):
        for appointment in self:
            if appointment.doctor_id.department_id:
                appointment.department_id = appointment.doctor_id.department_id

    @api.depends("doctor_id")
    def _compute_duration(self):
        for appointment in self:
            appointment.duration = appointment.doctor_id.slot_duration or appointment.duration or 0.5

    @api.depends("doctor_id")
    def _compute_fee(self):
        for appointment in self:
            appointment.fee = appointment.doctor_id.consultation_fee

    @api.depends("start", "duration")
    def _compute_stop(self):
        for appointment in self:
            appointment.stop = appointment.start and appointment.start + timedelta(hours=appointment.duration)

    @api.depends("checkin_time", "consultation_start")
    def _compute_waiting_minutes(self):
        for appointment in self:
            if appointment.checkin_time and appointment.consultation_start:
                delta = appointment.consultation_start - appointment.checkin_time
                appointment.waiting_minutes = max(0, int(delta.total_seconds() // 60))
            else:
                appointment.waiting_minutes = 0

    @api.depends("weight", "height")
    def _compute_bmi(self):
        for appointment in self:
            if appointment.weight > 0 and appointment.height > 0:
                bmi = appointment.weight / (appointment.height / 100) ** 2
                appointment.bmi = bmi
                appointment.bmi_category = (
                    "under" if bmi < 18.5 else "normal" if bmi < 25 else "over" if bmi < 30 else "obese"
                )
            else:
                appointment.bmi = 0
                appointment.bmi_category = False

    def _compute_lab_request_count(self):
        counts = dict(self.env["hospital.lab.request"]._read_group(
            [("appointment_id", "in", self.ids)], ["appointment_id"], ["__count"],
        ))
        for appointment in self:
            appointment.lab_request_count = counts.get(appointment, 0)

    @api.depends("name", "patient_id")
    def _compute_display_name(self):
        for appointment in self:
            appointment.display_name = " - ".join(filter(None, [appointment.name, appointment.patient_id.name]))

    # ------------------------------------------------------------------ constraints

    @api.constrains("start", "stop", "doctor_id", "patient_id", "state")
    def _check_overlap(self):
        """A doctor, or a patient, cannot have two active appointments at the same time."""
        for appointment in self:
            if appointment.state in INACTIVE_STATES or not appointment.start:
                continue
            base_domain = [
                ("id", "!=", appointment.id),
                ("state", "not in", INACTIVE_STATES),
                ("start", "<", appointment.stop),
                ("stop", ">", appointment.start),
            ]
            # sudo: the check must also see the appointments the user cannot read.
            clash = self.sudo().search(base_domain + [("doctor_id", "=", appointment.doctor_id.id)], limit=1)
            if clash:
                raise ValidationError(_(
                    "%(doctor)s already has appointment %(ref)s from %(start)s to %(stop)s.",
                    doctor=appointment.doctor_id.name, ref=clash.name,
                    start=format_datetime(self.env, clash.start, dt_format="short"),
                    stop=format_datetime(self.env, clash.stop, dt_format="short"),
                ))
            clash = self.sudo().search(base_domain + [("patient_id", "=", appointment.patient_id.id)], limit=1)
            if clash:
                raise ValidationError(_(
                    "%(patient)s already has appointment %(ref)s at that time.",
                    patient=appointment.patient_id.name, ref=clash.name,
                ))

    # ------------------------------------------------------------------ CRUD

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("hospital.appointment") or "/"
        return super().create(vals_list)

    def write(self, vals):
        if "start" in vals:
            vals.setdefault("reminder_sent", False)
        return super().write(vals)

    # ------------------------------------------------------------------ workflow

    def _check_state(self, allowed):
        wrong = self.filtered(lambda a: a.state not in allowed)
        if wrong:
            raise UserError(_(
                "Appointment %(ref)s is %(state)s: this action is not possible.",
                ref=wrong[0].name,
                state=dict(self._fields["state"]._description_selection(self.env))[wrong[0].state],
            ))

    def action_confirm(self):
        self._check_state(("draft",))
        self.write({"state": "confirmed"})
        self._send_patient_email("hospital_management.mail_template_appointment_confirmed")

    def action_check_in(self):
        self._check_state(("draft", "confirmed"))
        self.write({"state": "arrived", "checkin_time": fields.Datetime.now()})

    def action_start_consultation(self):
        self._check_state(("confirmed", "arrived"))
        now = fields.Datetime.now()
        for appointment in self:
            appointment.write({
                "state": "in_consultation",
                "consultation_start": now,
                "checkin_time": appointment.checkin_time or now,
            })

    def action_done(self):
        self._check_state(("arrived", "in_consultation"))
        now = fields.Datetime.now()
        for appointment in self:
            appointment.write({
                "state": "done",
                "done_time": now,
                "consultation_start": appointment.consultation_start or now,
                "checkin_time": appointment.checkin_time or now,
            })

    def action_cancel(self):
        self._check_state(("draft", "confirmed", "arrived"))
        self.write({"state": "cancelled"})

    def action_no_show(self):
        self._check_state(("draft", "confirmed"))
        self.write({"state": "no_show"})

    def action_reset_draft(self):
        self._check_state(INACTIVE_STATES)
        self.write({"state": "draft"})

    def _send_patient_email(self, template_xmlid):
        for appointment in self.filtered(lambda a: a.patient_id.email):
            appointment.message_post_with_source(
                template_xmlid, message_type="comment", subtype_xmlid="mail.mt_comment",
            )

    # ------------------------------------------------------------------ buttons

    def action_create_follow_up(self):
        self.ensure_one()
        context = {
            "default_patient_id": self.patient_id.id,
            "default_doctor_id": self.doctor_id.id,
            "default_follow_up_of_id": self.id,
            "default_appointment_type": "follow_up",
        }
        if self.follow_up_date:
            tz = pytz.timezone(self.env.user.tz or "UTC")
            local = tz.localize(datetime.combine(self.follow_up_date, time(9, 0)))
            context["default_start"] = fields.Datetime.to_string(local.astimezone(pytz.utc).replace(tzinfo=None))
        return {
            "type": "ir.actions.act_window",
            "name": _("Follow-up Appointment"),
            "res_model": "hospital.appointment",
            "view_mode": "form",
            "views": [(False, "form")],
            "context": context,
        }

    def action_request_lab(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Lab Request"),
            "res_model": "hospital.lab.request",
            "view_mode": "form",
            "views": [(False, "form")],
            "context": {
                "default_patient_id": self.patient_id.id,
                "default_doctor_id": self.doctor_id.id,
                "default_appointment_id": self.id,
            },
        }

    def action_view_lab_requests(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("hospital_management.action_hospital_lab_request")
        action["domain"] = [("appointment_id", "=", self.id)]
        action["context"] = {
            "default_patient_id": self.patient_id.id,
            "default_doctor_id": self.doctor_id.id,
            "default_appointment_id": self.id,
        }
        return action

    def action_view_patient_history(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("hospital_management.action_hospital_appointment")
        action["domain"] = [("patient_id", "=", self.patient_id.id), ("id", "!=", self.id)]
        action["name"] = _("Visits of %s", self.patient_id.name)
        action["context"] = {"search_default_filter_done": 1}
        return action

    def action_admit(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Admission"),
            "res_model": "hospital.admission",
            "view_mode": "form",
            "views": [(False, "form")],
            "context": {
                "default_patient_id": self.patient_id.id,
                "default_doctor_id": self.doctor_id.id,
                "default_appointment_id": self.id,
                "default_reason": self.reason,
            },
        }

    def action_print_prescription(self):
        return self.env.ref("hospital_management.action_report_prescription").report_action(self)

    # ------------------------------------------------------------------ cron

    @api.model
    def _cron_send_reminders(self):
        """Email patients the day before their confirmed appointment."""
        now = fields.Datetime.now()
        appointments = self.search([
            ("state", "=", "confirmed"),
            ("reminder_sent", "=", False),
            ("start", ">", now),
            ("start", "<=", now + timedelta(days=1)),
        ])
        appointments._send_patient_email("hospital_management.mail_template_appointment_reminder")
        appointments.write({"reminder_sent": True})

    # ------------------------------------------------------------------ dashboard

    @api.model
    def get_dashboard_data(self):
        """Figures of the dashboard, computed with the rights of the current user."""
        tz = pytz.timezone(self.env.user.tz or "UTC")
        today_date = fields.Date.context_today(self)

        def to_utc(day):
            return tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)

        day_start = to_utc(today_date)
        day_end = day_start + timedelta(days=1)
        month_start = to_utc(today_date.replace(day=1))
        today_domain = [("start", ">=", day_start), ("start", "<", day_end)]

        state_labels = dict(self._fields["state"]._description_selection(self.env))
        today = self.search(today_domain + [("state", "not in", INACTIVE_STATES)], order="start")
        kpi = {
            "today": len(today),
            "waiting": len(today.filtered(lambda a: a.state == "arrived")),
            "in_consultation": len(today.filtered(lambda a: a.state == "in_consultation")),
            "done": len(today.filtered(lambda a: a.state == "done")),
            "requests": self.search_count([("state", "=", "draft"), ("start", ">=", day_start)]),
        }
        waits = today.filtered("consultation_start").mapped("waiting_minutes")
        kpi["avg_wait"] = round(sum(waits) / len(waits)) if waits else 0

        data = {
            "kpi": kpi,
            "day_start": fields.Datetime.to_string(day_start),
            "day_end": fields.Datetime.to_string(day_end),
            "schedule": [{
                "id": a.id,
                "start": fields.Datetime.to_string(a.start),
                "patient": a.patient_id.name,
                "doctor": a.doctor_id.name,
                "state": a.state,
                "state_label": state_labels[a.state],
                "urgent": a.priority == "1",
            } for a in today[:15]],
            "departments": [],
            "wards": [],
            "admitted": None,
            "pending_labs": None,
            "abnormal_labs": None,
        }

        for department, count in self._read_group(
            [("start", ">=", month_start), ("state", "not in", INACTIVE_STATES)],
            ["department_id"], ["__count"], order="__count desc", limit=8,
        ):
            data["departments"].append({
                "id": department.id, "name": department.name or _("No Department"), "count": count,
            })

        Admission = self.env["hospital.admission"]
        if Admission.has_access("read"):
            data["admitted"] = Admission.search_count([("state", "=", "admitted")])
        Ward = self.env["hospital.ward"]
        if Ward.has_access("read"):
            for ward in Ward.search([]):
                data["wards"].append({
                    "id": ward.id,
                    "name": ward.name,
                    "total": ward.bed_count,
                    "occupied": ward.occupied_bed_count,
                    "rate": ward.occupancy_rate,
                })
            beds = sum(w["total"] for w in data["wards"])
            data["beds_total"] = beds
            data["beds_free"] = beds - sum(w["occupied"] for w in data["wards"])
        LabRequest = self.env["hospital.lab.request"]
        if LabRequest.has_access("read"):
            data["pending_labs"] = LabRequest.search_count([("state", "in", ("requested", "collected"))])
            data["abnormal_labs"] = LabRequest.search_count([
                ("state", "=", "done"), ("abnormal_count", ">", 0), ("result_date", ">=", day_start - timedelta(days=7)),
            ])
        return data
