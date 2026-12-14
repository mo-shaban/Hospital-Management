from odoo import _, fields, models
from odoo.exceptions import UserError


class HospitalAdmissionDischargeWizard(models.TransientModel):
    _name = "hospital.admission.discharge.wizard"
    _description = "Discharge Patient"

    admission_id = fields.Many2one("hospital.admission", required=True, readonly=True)
    patient_id = fields.Many2one(related="admission_id.patient_id")
    discharge_date = fields.Datetime(string="Discharge Date", required=True, default=fields.Datetime.now)
    discharge_condition = fields.Selection(
        selection=lambda self: self.env["hospital.admission"]._fields["discharge_condition"].selection,
        string="Condition at Discharge", required=True, default="recovered",
    )
    discharge_summary = fields.Text(string="Discharge Summary")
    discharge_instructions = fields.Text(string="Discharge Instructions")

    def action_confirm(self):
        self.ensure_one()
        admission = self.admission_id
        if admission.state != "admitted":
            raise UserError(_("Only admitted patients can be discharged."))
        admission.write({
            "state": "discharged",
            "discharge_date": self.discharge_date,
            "discharge_condition": self.discharge_condition,
            "discharge_summary": self.discharge_summary,
            "discharge_instructions": self.discharge_instructions,
        })
        admission.message_post(body=_("Patient discharged. The bed %s is available again.", admission.bed_id.display_name))
        return {"type": "ir.actions.act_window_close"}
