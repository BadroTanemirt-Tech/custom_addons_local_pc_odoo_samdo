from odoo import api, fields, models


class CrmLeadLost(models.TransientModel):
    _inherit = 'crm.lead.lost'

    lost_reason_category_id = fields.Many2one(
        'crm.lost.reason.category',
        string='Category',
        help='Filter Lost Reasons by category.'
    )

    @api.onchange('lost_reason_category_id')
    def _onchange_lost_reason_category_id(self):
        domain = []
        if self.lost_reason_category_id:
            domain = [('x_category_id', '=', self.lost_reason_category_id.id)]
            if self.lost_reason_id and self.lost_reason_id.x_category_id != self.lost_reason_category_id:
                self.lost_reason_id = False
        return {'domain': {'lost_reason_id': domain}}

    @api.onchange('lost_reason_id')
    def _onchange_lost_reason_id_set_category(self):
        if self.lost_reason_id:
            self.lost_reason_category_id = self.lost_reason_id.x_category_id
