from odoo import api, fields, models


class HospitalDoctor(models.Model):
    _name = "hospital.doctor"
    _description = "Doctor"
    _inherit = ["mail.thread", "mail.activity.mixin", "image.mixin"]
    _order = "name"

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    user_id = fields.Many2one(
        "res.users", string="Related User", tracking=True,
        domain=[("share", "=", False)],
        help="Odoo login of the doctor. Doctors only see their own appointments, "
             "admissions and lab requests.",
    )
    specialty_id = fields.Many2one("hospital.specialty", string="Specialty", tracking=True)
    department_id = fields.Many2one("hospital.department", string="Department", tracking=True)
    license_number = fields.Char(string="License Number")
    phone = fields.Char()
    email = fields.Char()
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id,
    )
    consultation_fee = fields.Monetary(currency_field="currency_id", tracking=True)
    slot_duration = fields.Float(
        string="Appointment Duration", default=0.5,
        help="Default length of an appointment with this doctor, in hours.",
    )
    bookable_online = fields.Boolean(
        string="Bookable Online", default=True,
        help="Patients can request an appointment with this doctor from the patient portal.",
    )
    appointment_ids = fields.One2many("hospital.appointment", "doctor_id", string="Appointments")
    appointment_count = fields.Integer(compute="_compute_appointment_count")

    _sql_constraints = [
        ("user_uniq", "unique(user_id)", "This user is already linked to another doctor."),
    ]

    @api.depends("appointment_ids")
    def _compute_appointment_count(self):
        counts = dict(self.env["hospital.appointment"]._read_group(
            [("doctor_id", "in", self.ids)], ["doctor_id"], ["__count"],
        ))
        for doctor in self:
            doctor.appointment_count = counts.get(doctor, 0)

    def action_view_appointments(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("hospital_management.action_hospital_appointment")
        action["domain"] = [("doctor_id", "=", self.id)]
        action["context"] = {"default_doctor_id": self.id}
        return action
