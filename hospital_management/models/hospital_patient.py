from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models

DOCTOR = "hospital_management.group_hospital_doctor"
DOCTOR_LAB = "hospital_management.group_hospital_doctor,hospital_management.group_hospital_lab"


class HospitalPatient(models.Model):
    _name = "hospital.patient"
    _description = "Patient"
    _inherit = ["mail.thread", "mail.activity.mixin", "image.mixin"]
    _order = "name"
    _rec_names_search = ["name", "ref", "national_id", "phone"]

    ref = fields.Char(string="Patient ID", readonly=True, copy=False, index=True)
    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    partner_id = fields.Many2one(
        "res.partner", string="Contact", ondelete="restrict", copy=False,
        help="Contact used for emails and for the patient portal. Created automatically.",
    )
    phone = fields.Char(related="partner_id.phone", readonly=False)
    email = fields.Char(related="partner_id.email", readonly=False)
    gender = fields.Selection([("male", "Male"), ("female", "Female")], tracking=True)
    date_of_birth = fields.Date(string="Date of Birth", tracking=True)
    age = fields.Integer(string="Age (Years)", compute="_compute_age")
    age_display = fields.Char(string="Age", compute="_compute_age")
    blood_type = fields.Selection([
        ("a+", "A+"), ("a-", "A-"), ("b+", "B+"), ("b-", "B-"),
        ("ab+", "AB+"), ("ab-", "AB-"), ("o+", "O+"), ("o-", "O-"),
    ], string="Blood Type", tracking=True)
    marital_status = fields.Selection([
        ("single", "Single"), ("married", "Married"), ("divorced", "Divorced"), ("widowed", "Widowed"),
    ], string="Marital Status")
    national_id = fields.Char(string="National ID / Iqama", copy=False, tracking=True)
    nationality_id = fields.Many2one("res.country", string="Nationality")
    emergency_contact = fields.Char(string="Emergency Contact")
    emergency_phone = fields.Char(string="Emergency Phone")
    emergency_relation = fields.Char(string="Relationship")
    insurance_company = fields.Char(string="Insurance Company")
    insurance_number = fields.Char(string="Insurance Number")
    insurance_expiry = fields.Date(string="Insurance Expiry")
    allergy_ids = fields.Many2many("hospital.allergy", string="Allergies")
    chronic_disease_ids = fields.Many2many("hospital.chronic.disease", string="Chronic Diseases")
    medical_notes = fields.Text(string="Medical Notes", groups=DOCTOR)

    appointment_ids = fields.One2many("hospital.appointment", "patient_id", string="Appointments")
    admission_ids = fields.One2many("hospital.admission", "patient_id", string="Admissions")
    prescription_line_ids = fields.One2many(
        "hospital.prescription.line", "patient_id", string="Medication History", groups=DOCTOR,
    )
    lab_request_ids = fields.One2many(
        "hospital.lab.request", "patient_id", string="Lab Requests", groups=DOCTOR_LAB,
    )
    appointment_count = fields.Integer(compute="_compute_counts")
    admission_count = fields.Integer(compute="_compute_counts")
    lab_request_count = fields.Integer(compute="_compute_lab_request_count", groups=DOCTOR_LAB)
    is_admitted = fields.Boolean(string="Admitted", compute="_compute_is_admitted", store=True)
    last_visit = fields.Datetime(string="Last Visit", compute="_compute_last_visit")

    _sql_constraints = [
        ("national_id_uniq", "unique(national_id)", "Another patient already has this National ID."),
        ("ref_uniq", "unique(ref)", "The patient ID must be unique."),
    ]

    @api.depends("date_of_birth")
    def _compute_age(self):
        today = fields.Date.context_today(self)
        for patient in self:
            if not patient.date_of_birth or patient.date_of_birth > today:
                patient.age = 0
                patient.age_display = False
                continue
            delta = relativedelta(today, patient.date_of_birth)
            patient.age = delta.years
            if delta.years >= 2:
                patient.age_display = _("%s years", delta.years)
            elif delta.years * 12 + delta.months >= 1:
                patient.age_display = _("%s months", delta.years * 12 + delta.months)
            else:
                patient.age_display = _("%s days", (today - patient.date_of_birth).days)

    def _compute_counts(self):
        for field, model in (("appointment_count", "hospital.appointment"),
                             ("admission_count", "hospital.admission")):
            counts = dict(self.env[model]._read_group(
                [("patient_id", "in", self.ids)], ["patient_id"], ["__count"],
            ))
            for patient in self:
                patient[field] = counts.get(patient, 0)

    def _compute_lab_request_count(self):
        counts = dict(self.env["hospital.lab.request"]._read_group(
            [("patient_id", "in", self.ids)], ["patient_id"], ["__count"],
        ))
        for patient in self:
            patient.lab_request_count = counts.get(patient, 0)

    @api.depends("admission_ids.state")
    def _compute_is_admitted(self):
        for patient in self:
            patient.is_admitted = any(a.state == "admitted" for a in patient.admission_ids)

    def _compute_last_visit(self):
        last = dict(self.env["hospital.appointment"]._read_group(
            [("patient_id", "in", self.ids), ("state", "=", "done")], ["patient_id"], ["start:max"],
        ))
        for patient in self:
            patient.last_visit = last.get(patient, False)

    @api.depends("name", "ref")
    def _compute_display_name(self):
        for patient in self:
            patient.display_name = f"[{patient.ref}] {patient.name}" if patient.ref else patient.name

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("ref"):
                vals["ref"] = self.env["ir.sequence"].next_by_code("hospital.patient") or "/"
            if not vals.get("partner_id"):
                partner = self.env["res.partner"].create({
                    "name": vals.get("name"),
                    "phone": vals.get("phone"),
                    "email": vals.get("email"),
                })
                vals["partner_id"] = partner.id
        return super().create(vals_list)

    def write(self, vals):
        if "name" in vals:
            # Keep the automatically created contact in sync with the patient name.
            for patient in self:
                if patient.partner_id and patient.partner_id.name == patient.name:
                    patient.partner_id.name = vals["name"]
        return super().write(vals)

    def _action_related(self, xml_id, extra_context=None):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id(xml_id)
        action["domain"] = [("patient_id", "=", self.id)]
        action["context"] = {"default_patient_id": self.id, **(extra_context or {})}
        return action

    def action_view_appointments(self):
        return self._action_related("hospital_management.action_hospital_appointment")

    def action_view_admissions(self):
        return self._action_related("hospital_management.action_hospital_admission")

    def action_view_lab_requests(self):
        return self._action_related("hospital_management.action_hospital_lab_request")

    def action_book_appointment(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("New Appointment"),
            "res_model": "hospital.appointment",
            "view_mode": "form",
            "views": [(False, "form")],
            "context": {"default_patient_id": self.id},
        }
