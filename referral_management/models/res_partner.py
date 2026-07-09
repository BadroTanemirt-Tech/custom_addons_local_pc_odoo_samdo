from odoo import models, fields, api

class ResPartner(models.Model):
    _inherit = 'res.partner'

    referrer_id = fields.Many2one('res.partner', string='Referrer', domain="[('id', '!=', id)]")
    number_referral = fields.Integer(string='Number Referral', compute='_compute_number_referral', store=True)
    number_opportunity = fields.Integer(string='Number Opportunity', compute='_compute_opportunity_stats', store=True)
    total_revenue = fields.Float(string='Total Revenue', compute='_compute_opportunity_stats', store=True)
    referred_partners_ids = fields.One2many('res.partner', 'referrer_id', string='Referred Partners')
    referred_opportunities_ids = fields.Many2many('crm.lead', compute='_compute_referred_opportunities', string='Referred Opportunities')

    @api.depends('referred_partners_ids')
    def _compute_number_referral(self):
        for partner in self:
            partner.number_referral = len(partner.referred_partners_ids)

    @api.depends('referred_partners_ids')
    def _compute_opportunity_stats(self):
        for partner in self:
            opportunities = self.env['crm.lead'].search([
                ('partner_id', 'in', partner.referred_partners_ids.ids),
                ('type', '=', 'opportunity')
            ])
            partner.number_opportunity = len(opportunities)
            partner.total_revenue = sum(opportunities.mapped('expected_revenue'))

    @api.depends('referred_partners_ids')
    def _compute_referred_opportunities(self):
        for partner in self:
            opportunities = self.env['crm.lead'].search([
                ('partner_id', 'in', partner.referred_partners_ids.ids),
                ('type', '=', 'opportunity')
            ])
            partner.referred_opportunities_ids = opportunities