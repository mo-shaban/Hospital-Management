from odoo import api, fields, models


class HospitalSpecialty(models.Model):
    _name = "hospital.specialty"
    _description = "Medical Specialty"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    doctor_ids = fields.One2many("hospital.doctor", "specialty_id", string="Doctors")


class HospitalDepartment(models.Model):
    _name = "hospital.department"
    _description = "Hospital Department"
    _inherit = ["mail.thread"]
    _order = "sequence, name"

    name = fields.Char(required=True, translate=True, tracking=True)
    code = fields.Char(help="Short code shown on reports, e.g. CARD or PED.")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    head_doctor_id = fields.Many2one("hospital.doctor", string="Head of Department", tracking=True)
    description = fields.Text(translate=True)
    doctor_ids = fields.One2many("hospital.doctor", "department_id", string="Doctors")
    ward_ids = fields.One2many("hospital.ward", "department_id", string="Wards")
    doctor_count = fields.Integer(compute="_compute_counts")
    ward_count = fields.Integer(compute="_compute_counts")

    @api.depends("doctor_ids", "ward_ids")
    def _compute_counts(self):
        for department in self:
            department.doctor_count = len(department.doctor_ids)
            department.ward_count = len(department.ward_ids)


class HospitalAllergy(models.Model):
    _name = "hospital.allergy"
    _description = "Allergy"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    color = fields.Integer()


class HospitalChronicDisease(models.Model):
    _name = "hospital.chronic.disease"
    _description = "Chronic Disease"
    _order = "name"

    name = fields.Char(required=True, translate=True)
    color = fields.Integer()
