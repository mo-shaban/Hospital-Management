from odoo import api, fields, models


class HospitalWard(models.Model):
    _name = "hospital.ward"
    _description = "Ward"
    _order = "sequence, name"

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    color = fields.Integer()
    department_id = fields.Many2one("hospital.department", string="Department")
    ward_type = fields.Selection([
        ("general", "General"),
        ("private", "Private Rooms"),
        ("icu", "Intensive Care (ICU)"),
        ("pediatric", "Pediatric"),
        ("maternity", "Maternity"),
        ("emergency", "Emergency"),
        ("surgical", "Surgical"),
    ], string="Type", default="general", required=True)
    floor = fields.Char()
    bed_ids = fields.One2many("hospital.bed", "ward_id", string="Beds")
    bed_count = fields.Integer(string="Number of Beds", compute="_compute_beds")
    occupied_bed_count = fields.Integer(string="Occupied", compute="_compute_beds")
    available_bed_count = fields.Integer(string="Available", compute="_compute_beds")
    occupancy_rate = fields.Integer(string="Occupancy (%)", compute="_compute_beds")

    @api.depends("bed_ids.state", "bed_ids.active")
    def _compute_beds(self):
        for ward in self:
            beds = ward.bed_ids
            ward.bed_count = len(beds)
            ward.occupied_bed_count = len(beds.filtered(lambda b: b.state == "occupied"))
            ward.available_bed_count = len(beds.filtered(lambda b: b.state == "available"))
            ward.occupancy_rate = round(100 * ward.occupied_bed_count / ward.bed_count) if beds else 0

    def action_view_beds(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("hospital_management.action_hospital_bed_board")
        action["domain"] = [("ward_id", "=", self.id)]
        action["context"] = {"default_ward_id": self.id}
        return action


class HospitalBed(models.Model):
    _name = "hospital.bed"
    _description = "Bed"
    _order = "ward_id, sequence, name"

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    ward_id = fields.Many2one("hospital.ward", required=True, ondelete="cascade", index=True)
    department_id = fields.Many2one(related="ward_id.department_id", store=True)
    ward_type = fields.Selection(related="ward_id.ward_type", store=True)
    under_maintenance = fields.Boolean(string="Out of Service")
    admission_ids = fields.One2many("hospital.admission", "bed_id", string="Admissions")
    current_admission_id = fields.Many2one(
        "hospital.admission", string="Current Admission", compute="_compute_state", store=True,
    )
    current_patient_id = fields.Many2one(
        related="current_admission_id.patient_id", string="Current Patient",
    )
    current_doctor_id = fields.Many2one(related="current_admission_id.doctor_id", string="Attending Doctor")
    admitted_since = fields.Datetime(related="current_admission_id.admission_date", string="Admitted Since")
    state = fields.Selection([
        ("available", "Available"),
        ("occupied", "Occupied"),
        ("maintenance", "Out of Service"),
    ], compute="_compute_state", store=True, group_expand=True)

    _sql_constraints = [
        ("name_ward_uniq", "unique(ward_id, name)", "Bed names must be unique within a ward."),
    ]

    @api.depends("admission_ids.state", "under_maintenance")
    def _compute_state(self):
        for bed in self:
            admission = bed.admission_ids.filtered(lambda a: a.state == "admitted")[:1]
            bed.current_admission_id = admission
            if admission:
                bed.state = "occupied"
            elif bed.under_maintenance:
                bed.state = "maintenance"
            else:
                bed.state = "available"

    @api.depends("name", "ward_id")
    def _compute_display_name(self):
        for bed in self:
            bed.display_name = f"{bed.ward_id.name} / {bed.name}" if bed.ward_id else bed.name

    def action_open_admission(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "res_model": "hospital.admission",
            "view_mode": "form",
            "views": [(False, "form")],
            "res_id": self.current_admission_id.id,
            "context": {"default_bed_id": self.id, "default_ward_id": self.ward_id.id},
        }
