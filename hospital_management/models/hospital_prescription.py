from odoo import api, fields, models

ROUTES = [
    ("oral", "Oral"),
    ("iv", "Intravenous (IV)"),
    ("im", "Intramuscular (IM)"),
    ("sc", "Subcutaneous"),
    ("topical", "Topical"),
    ("inhaled", "Inhaled"),
    ("drops", "Eye / Ear Drops"),
    ("other", "Other"),
]


class HospitalMedicine(models.Model):
    _name = "hospital.medicine"
    _description = "Medicine"
    _order = "name"

    name = fields.Char(string="Brand Name", required=True)
    generic_name = fields.Char(string="Generic Name")
    form = fields.Selection([
        ("tablet", "Tablet"),
        ("capsule", "Capsule"),
        ("syrup", "Syrup"),
        ("injection", "Injection"),
        ("cream", "Cream / Ointment"),
        ("drops", "Drops"),
        ("inhaler", "Inhaler"),
        ("sachet", "Sachet"),
        ("other", "Other"),
    ], default="tablet", required=True)
    strength = fields.Char(help="e.g. 500 mg, 5 mg/ml")
    route = fields.Selection(ROUTES, string="Default Route", default="oral")
    default_dose = fields.Char(string="Default Dose", help="e.g. 1 tablet")
    notes = fields.Text()
    active = fields.Boolean(default=True)

    @api.depends("name", "strength")
    def _compute_display_name(self):
        for medicine in self:
            medicine.display_name = " ".join(filter(None, [medicine.name, medicine.strength]))


class HospitalPrescriptionLine(models.Model):
    _name = "hospital.prescription.line"
    _description = "Prescription Line"
    _order = "prescribed_on desc, sequence, id"

    sequence = fields.Integer(default=10)
    appointment_id = fields.Many2one("hospital.appointment", required=True, ondelete="cascade", index=True)
    patient_id = fields.Many2one(related="appointment_id.patient_id", store=True, index=True)
    doctor_id = fields.Many2one(related="appointment_id.doctor_id", store=True)
    prescribed_on = fields.Datetime(related="appointment_id.start", store=True, string="Prescribed On")
    medicine_id = fields.Many2one("hospital.medicine", required=True)
    dose = fields.Char()
    frequency = fields.Selection([
        ("once", "Once a day"),
        ("twice", "Twice a day"),
        ("three", "3 times a day"),
        ("four", "4 times a day"),
        ("bedtime", "At bedtime"),
        ("as_needed", "When needed"),
    ], default="twice")
    route = fields.Selection(ROUTES, default="oral")
    duration_days = fields.Integer(string="Days", default=5)
    instructions = fields.Char(help="e.g. after meals")

    @api.onchange("medicine_id")
    def _onchange_medicine_id(self):
        if self.medicine_id.default_dose:
            self.dose = self.medicine_id.default_dose
        if self.medicine_id.route:
            self.route = self.medicine_id.route
