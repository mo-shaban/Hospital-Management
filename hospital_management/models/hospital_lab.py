from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HospitalLabTest(models.Model):
    _name = "hospital.lab.test"
    _description = "Lab Test"
    _order = "category, name"

    name = fields.Char(required=True, translate=True)
    code = fields.Char()
    active = fields.Boolean(default=True)
    category = fields.Selection([
        ("hematology", "Hematology"),
        ("biochemistry", "Biochemistry"),
        ("hormones", "Hormones"),
        ("immunology", "Immunology"),
        ("microbiology", "Microbiology"),
        ("urinalysis", "Urinalysis"),
        ("other", "Other"),
    ], default="biochemistry", required=True)
    sample_type = fields.Selection([
        ("blood", "Blood"),
        ("urine", "Urine"),
        ("stool", "Stool"),
        ("swab", "Swab"),
        ("other", "Other"),
    ], string="Sample", default="blood", required=True)
    unit = fields.Char()
    normal_min = fields.Float(string="Normal Min", digits=(12, 2))
    normal_max = fields.Float(string="Normal Max", digits=(12, 2))
    normal_text = fields.Char(
        string="Normal Value", help="For qualitative tests, e.g. Negative. Used when there is no numeric range.",
    )
    normal_range = fields.Char(string="Normal Range", compute="_compute_normal_range")

    @api.depends("normal_min", "normal_max", "normal_text", "unit")
    def _compute_normal_range(self):
        for test in self:
            if test.normal_min or test.normal_max:
                test.normal_range = f"{test.normal_min:g} - {test.normal_max:g} {test.unit or ''}".strip()
            else:
                test.normal_range = test.normal_text or False

    def _get_flag(self, result):
        """Return low/normal/high for a numeric result, False if it cannot be judged."""
        self.ensure_one()
        if not (self.normal_min or self.normal_max) or not result:
            return False
        try:
            value = float(result.strip().replace(",", "."))
        except ValueError:
            return False
        if value < self.normal_min:
            return "low"
        if self.normal_max and value > self.normal_max:
            return "high"
        return "normal"


class HospitalLabRequest(models.Model):
    _name = "hospital.lab.request"
    _description = "Lab Request"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "request_date desc, id desc"

    name = fields.Char(string="Reference", readonly=True, copy=False, default=lambda self: _("New"))
    patient_id = fields.Many2one("hospital.patient", required=True, tracking=True, index=True)
    doctor_id = fields.Many2one("hospital.doctor", string="Requested By", required=True, tracking=True)
    appointment_id = fields.Many2one("hospital.appointment", string="Appointment", index=True)
    admission_id = fields.Many2one("hospital.admission", string="Admission", index=True)
    request_date = fields.Datetime(string="Requested On", default=fields.Datetime.now, required=True)
    priority = fields.Selection([("0", "Routine"), ("1", "Urgent")], default="0", tracking=True)
    state = fields.Selection([
        ("requested", "Requested"),
        ("collected", "Sample Collected"),
        ("done", "Results Ready"),
        ("cancelled", "Cancelled"),
    ], default="requested", required=True, tracking=True, group_expand=True)
    collected_date = fields.Datetime(string="Sample Collected On", readonly=True, copy=False)
    result_date = fields.Datetime(string="Results On", readonly=True, copy=False)
    technician_id = fields.Many2one("res.users", string="Validated By", readonly=True, copy=False)
    clinical_note = fields.Text(string="Clinical Information")
    result_note = fields.Text(string="Lab Comment")
    result_line_ids = fields.One2many("hospital.lab.result", "request_id", string="Tests", copy=True)
    test_count = fields.Integer(compute="_compute_abnormal", store=True)
    abnormal_count = fields.Integer(string="Abnormal Results", compute="_compute_abnormal", store=True)

    @api.depends("result_line_ids.flag")
    def _compute_abnormal(self):
        for request in self:
            request.test_count = len(request.result_line_ids)
            request.abnormal_count = len(request.result_line_ids.filtered(lambda r: r.flag in ("low", "high")))

    @api.depends("name", "patient_id")
    def _compute_display_name(self):
        for request in self:
            request.display_name = " - ".join(filter(None, [request.name, request.patient_id.name]))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == _("New"):
                vals["name"] = self.env["ir.sequence"].next_by_code("hospital.lab.request") or "/"
        return super().create(vals_list)

    def action_collect(self):
        if any(r.state != "requested" for r in self):
            raise UserError(_("The sample can only be collected on a requested lab test."))
        if any(not r.result_line_ids for r in self):
            raise UserError(_("Add at least one test to the request."))
        self.write({"state": "collected", "collected_date": fields.Datetime.now()})

    def action_validate(self):
        for request in self:
            if request.state not in ("requested", "collected"):
                raise UserError(_("Only open lab requests can be validated."))
            missing = request.result_line_ids.filtered(lambda r: not r.result)
            if not request.result_line_ids or missing:
                raise UserError(_(
                    "Enter a result for every test before validating %(ref)s (missing: %(tests)s).",
                    ref=request.name, tests=", ".join(missing.test_id.mapped("name")) or "-",
                ))
            now = fields.Datetime.now()
            request.write({
                "state": "done",
                "result_date": now,
                "collected_date": request.collected_date or now,
                "technician_id": self.env.user.id,
            })
            request._notify_doctor()

    def _notify_doctor(self):
        """Tell the requesting doctor that the results are ready."""
        self.ensure_one()
        user = self.doctor_id.user_id
        if not user:
            return
        summary = _("Lab results ready: %s", self.patient_id.name)
        if self.abnormal_count:
            summary = _("Abnormal lab results: %s", self.patient_id.name)
        self.activity_schedule(
            act_type_xmlid="mail.mail_activity_data_todo",
            summary=summary,
            user_id=user.id,
        )

    def action_cancel(self):
        if any(r.state == "done" for r in self):
            raise UserError(_("Validated results cannot be cancelled."))
        self.write({"state": "cancelled"})

    def action_reset(self):
        self.write({"state": "requested", "result_date": False, "technician_id": False})

    def action_print(self):
        return self.env.ref("hospital_management.action_report_lab").report_action(self)


class HospitalLabResult(models.Model):
    _name = "hospital.lab.result"
    _description = "Lab Test Result"
    _order = "request_id, sequence, id"

    sequence = fields.Integer(default=10)
    request_id = fields.Many2one("hospital.lab.request", required=True, ondelete="cascade", index=True)
    patient_id = fields.Many2one(related="request_id.patient_id", store=True)
    state = fields.Selection(related="request_id.state")
    test_id = fields.Many2one("hospital.lab.test", string="Test", required=True)
    result = fields.Char()
    unit = fields.Char(related="test_id.unit")
    normal_range = fields.Char(related="test_id.normal_range")
    flag = fields.Selection([
        ("low", "Low"),
        ("normal", "Normal"),
        ("high", "High"),
    ], compute="_compute_flag", store=True)

    @api.depends("result", "test_id.normal_min", "test_id.normal_max")
    def _compute_flag(self):
        for line in self:
            line.flag = line.test_id._get_flag(line.result) if line.test_id else False
