import math

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

DOCTOR = "hospital_management.group_hospital_doctor"
DOCTOR_LAB = "hospital_management.group_hospital_doctor,hospital_management.group_hospital_lab"


class HospitalAdmission(models.Model):
    _name = "hospital.admission"
    _description = "Inpatient Admission"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "admission_date desc, id desc"

    name = fields.Char(string="Reference", readonly=True, copy=False, default=lambda self: _("New"))
    patient_id = fields.Many2one("hospital.patient", required=True, tracking=True, index=True)
    doctor_id = fields.Many2one("hospital.doctor", string="Attending Doctor", required=True, tracking=True)
    department_id = fields.Many2one(
        "hospital.department", compute="_compute_department_id", store=True, readonly=False,
    )
    appointment_id = fields.Many2one("hospital.appointment", string="From Appointment", copy=False)
    ward_id = fields.Many2one("hospital.ward", string="Ward", tracking=True)
    bed_id = fields.Many2one(
        "hospital.bed", string="Bed", tracking=True,
        domain="[('state', '=', 'available'), ('ward_id', '=?', ward_id)]",
    )
    admission_type = fields.Selection([
        ("emergency", "Emergency"),
        ("planned", "Planned"),
        ("referral", "Referral"),
    ], string="Type", default="planned", required=True)
    state = fields.Selection([
        ("draft", "Draft"),
        ("admitted", "Admitted"),
        ("discharged", "Discharged"),
        ("cancelled", "Cancelled"),
    ], default="draft", required=True, tracking=True, group_expand=True)
    admission_date = fields.Datetime(string="Admission Date", default=fields.Datetime.now, required=True)
    expected_discharge_date = fields.Date(string="Expected Discharge")
    discharge_date = fields.Datetime(string="Discharge Date", readonly=True, copy=False, tracking=True)
    length_of_stay = fields.Integer(string="Length of Stay (days)", compute="_compute_length_of_stay")
    reason = fields.Text(string="Reason for Admission")
    patient_ref = fields.Char(related="patient_id.ref", string="Patient ID")
    patient_age = fields.Char(related="patient_id.age_display", string="Age")
    patient_gender = fields.Selection(related="patient_id.gender", string="Gender")
    patient_blood_type = fields.Selection(related="patient_id.blood_type", string="Blood Type")
    patient_allergy_ids = fields.Many2many(related="patient_id.allergy_ids", string="Allergies")

    # Clinical: doctors only
    diagnosis = fields.Text(groups=DOCTOR)
    treatment_summary = fields.Text(string="Treatment Given", groups=DOCTOR)
    discharge_summary = fields.Text(string="Discharge Summary", groups=DOCTOR)
    discharge_instructions = fields.Text(string="Discharge Instructions", groups=DOCTOR)
    discharge_condition = fields.Selection([
        ("recovered", "Recovered"),
        ("improved", "Improved"),
        ("referred", "Referred to Another Facility"),
        ("against_advice", "Left Against Medical Advice"),
        ("deceased", "Deceased"),
    ], string="Condition at Discharge", tracking=True, copy=False)
    lab_request_ids = fields.One2many(
        "hospital.lab.request", "admission_id", string="Lab Requests", copy=False, groups=DOCTOR_LAB,
    )

    # ------------------------------------------------------------------ computes

    @api.depends("doctor_id", "ward_id")
    def _compute_department_id(self):
        for admission in self:
            department = admission.ward_id.department_id or admission.doctor_id.department_id
            if department:
                admission.department_id = department

    @api.depends("admission_date", "discharge_date", "state")
    def _compute_length_of_stay(self):
        now = fields.Datetime.now()
        for admission in self:
            if admission.state not in ("admitted", "discharged") or not admission.admission_date:
                admission.length_of_stay = 0
                continue
            end = admission.discharge_date or now
            # A started day counts as a hospital day, with a minimum of one.
            days = (end - admission.admission_date).total_seconds() / 86400
            admission.length_of_stay = max(1, math.ceil(days))

    @api.depends("name", "patient_id")
    def _compute_display_name(self):
        for admission in self:
            admission.display_name = " - ".join(filter(None, [admission.name, admission.patient_id.name]))

    @api.onchange("bed_id")
    def _onchange_bed_id(self):
        if self.bed_id:
            self.ward_id = self.bed_id.ward_id

    @api.onchange("ward_id")
    def _onchange_ward_id(self):
        if self.bed_id and self.bed_id.ward_id != self.ward_id:
            self.bed_id = False

    # ------------------------------------------------------------------ constraints

    @api.constrains("state", "bed_id", "patient_id")
    def _check_occupancy(self):
        Admission = self.sudo()
        for admission in self.filtered(lambda a: a.state == "admitted"):
            if not admission.bed_id:
                raise ValidationError(_("Choose a bed for %s before admitting the patient.", admission.patient_id.name))
            if admission.bed_id.under_maintenance:
                raise ValidationError(_("Bed %s is out of service.", admission.bed_id.display_name))
            other = Admission.search([
                ("id", "!=", admission.id), ("state", "=", "admitted"), ("bed_id", "=", admission.bed_id.id),
            ], limit=1)
            if other:
                raise ValidationError(_(
                    "Bed %(bed)s is already occupied by %(patient)s.",
                    bed=admission.bed_id.display_name, patient=other.patient_id.name,
                ))
            other = Admission.search([
                ("id", "!=", admission.id), ("state", "=", "admitted"), ("patient_id", "=", admission.patient_id.id),
            ], limit=1)
            if other:
                raise ValidationError(_(
                    "%(patient)s is already admitted (%(ref)s).", patient=admission.patient_id.name, ref=other.name,
                ))

    @api.constrains("admission_date", "discharge_date")
    def _check_dates(self):
        for admission in self:
            if admission.discharge_date and admission.discharge_date < admission.admission_date:
                raise ValidationError(_("The discharge date cannot be before the admission date."))

    # ------------------------------------------------------------------ CRUD / workflow

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("hospital.admission") or "/"
        return super().create(vals_list)

    def unlink(self):
        if any(a.state in ("admitted", "discharged") for a in self):
            raise UserError(_("Only draft or cancelled admissions can be deleted."))
        return super().unlink()

    def action_admit(self):
        for admission in self:
            if admission.state != "draft":
                raise UserError(_("Only draft admissions can be admitted."))
            admission.write({"state": "admitted", "ward_id": admission.bed_id.ward_id.id or admission.ward_id.id})

    def action_discharge(self):
        self.ensure_one()
        if self.state != "admitted":
            raise UserError(_("Only admitted patients can be discharged."))
        return {
            "type": "ir.actions.act_window",
            "name": _("Discharge Patient"),
            "res_model": "hospital.admission.discharge.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_admission_id": self.id},
        }

    def action_cancel(self):
        if any(a.state != "draft" for a in self):
            raise UserError(_("Only draft admissions can be cancelled."))
        self.write({"state": "cancelled"})

    def action_reset_draft(self):
        if any(a.state != "cancelled" for a in self):
            raise UserError(_("Only cancelled admissions can be reset to draft."))
        self.write({"state": "draft"})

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
                "default_admission_id": self.id,
            },
        }

    def action_print_discharge(self):
        return self.env.ref("hospital_management.action_report_discharge").report_action(self)
