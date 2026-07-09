from odoo import models, fields, api

class CrmLead(models.Model):
    _inherit = 'crm.lead'

    referred_by_id = fields.Many2one(
        'res.partner', 
        string='Referred by', 
        compute='_compute_referred_by', 
        store=True, 
        readonly=True
    )

    @api.depends('partner_id', 'partner_id.referrer_id')
    def _compute_referred_by(self):
        for lead in self:
            if lead.partner_id:
                lead.referred_by_id = lead.partner_id.referrer_id
            else:
                lead.referred_by_id = False