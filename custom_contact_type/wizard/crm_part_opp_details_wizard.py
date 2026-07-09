from odoo import models, fields, api, _
from datetime import timedelta
from collections import Counter

class CRMPartOppDetailsWizard(models.TransientModel):
    _name = 'crm.part.opp.details.wizard'
    _description = 'Part Number Opportunity Details'

    reference = fields.Char(string='Part Number', required=True)
    period = fields.Selection([
        ('week', '1 Week'),
        ('2weeks', '2 Weeks'),
        ('month', '1 Month'),
        ('2months', '2 Months'),
        ('3months', '3 Months'),
        ('6months', '6 Months'),
        ('9months', '9 Months'),
        ('12months', '12 Months')
    ], string='Period', default='month', required=True)

    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    avg_cost = fields.Monetary(string='Avg Cost (Unit)', compute='_compute_stats', readonly=True, currency_field='currency_id')
    avg_price = fields.Monetary(string='Avg Price (Unit)', compute='_compute_stats', readonly=True, currency_field='currency_id')
    win_percentage = fields.Float(string='Win Percentage', compute='_compute_stats', readonly=True)
    most_common_vendor_id = fields.Many2one('vendor.list.names', string='Most Common Vendor', compute='_compute_stats', readonly=True)
    opportunity_ids = fields.Many2many('crm.lead', string='Opportunities', compute='_compute_stats', readonly=True)

    @api.depends('reference', 'period')
    def _compute_stats(self):
        for wizard in self:
            if not wizard.reference:
                wizard.avg_cost = 0.0
                wizard.avg_price = 0.0
                wizard.win_percentage = 0.0
                wizard.most_common_vendor_id = False
                wizard.opportunity_ids = [(6, 0, [])]
                continue

            # Calculate date limit
            now = fields.Datetime.now()
            date_limit = False
            if wizard.period == 'week':
                date_limit = now - timedelta(days=7)
            elif wizard.period == '2weeks':
                date_limit = now - timedelta(days=14)
            elif wizard.period == 'month':
                date_limit = now - timedelta(days=30)
            elif wizard.period == '2months':
                date_limit = now - timedelta(days=60)
            elif wizard.period == '3months':
                date_limit = now - timedelta(days=90)
            elif wizard.period == '6months':
                date_limit = now - timedelta(days=180)
            elif wizard.period == '9months':
                date_limit = now - timedelta(days=270)
            elif wizard.period == '12months':
                date_limit = now - timedelta(days=365)

            domain = [('reference', '=', wizard.reference)]
            if date_limit:
                domain.append(('create_date', '>=', date_limit))

            lines = self.env['customer.need.line'].search(domain)
            leads = lines.mapped('lead_id')

            # Set the analysis_reference on each lead so it triggers computation
            for lead in leads:
                lead.analysis_reference = wizard.reference

            wizard.opportunity_ids = [(6, 0, leads.ids)]

            if lines:
                # Stats calculation - Calculate unit prices (price/quantity, cost/quantity)
                # Ignore zero values to keep average accurate
                total_unit_cost = 0.0
                total_unit_price = 0.0
                cost_count = 0
                price_count = 0

                for line in lines:
                    quantity = line.quantity if hasattr(line, 'quantity') and line.quantity else 1
                    if quantity > 0:
                        # Only include non-zero costs
                        if line.cost and line.cost > 0:
                            total_unit_cost += line.cost / quantity
                            cost_count += 1
                        
                        # Only include non-zero prices
                        if line.price and line.price > 0:
                            total_unit_price += line.price / quantity
                            price_count += 1

                wizard.avg_cost = total_unit_cost / cost_count if cost_count > 0 else 0.0
                wizard.avg_price = total_unit_price / price_count if price_count > 0 else 0.0

                # Win percentage
                won_leads = leads.filtered(lambda l: l.stage_id.is_won or l.stage_id.name in ('Won', 'WON'))
                wizard.win_percentage = (len(won_leads) / len(leads) * 100.0) if leads else 0.0

                # Most common vendor
                vendors = lines.mapped('vendor_company_id').filtered(lambda v: v)
                if vendors:
                    most_common = Counter(vendors.ids).most_common(1)
                    if most_common:
                        wizard.most_common_vendor_id = most_common[0][0]
                    else:
                        wizard.most_common_vendor_id = False
                else:
                    wizard.most_common_vendor_id = False
            else:
                wizard.avg_cost = 0.0
                wizard.avg_price = 0.0
                wizard.win_percentage = 0.0
                wizard.most_common_vendor_id = False

class CRMLead(models.Model):
    _inherit = 'crm.lead'
    
    # Store the analysis reference - this triggers recomputation when set
    analysis_reference = fields.Char(string='Analysis Reference')
    
    # Non-stored fields for the analysis wizard
    analysis_selling_price = fields.Monetary(
        string='Price (Unit)',
        compute='_compute_analysis_prices',
        currency_field='company_currency',
        compute_sudo=True
    )
    analysis_cost_price = fields.Monetary(
        string='Cost (Unit)',
        compute='_compute_analysis_prices',
        currency_field='company_currency',
        compute_sudo=True
    )
    
    @api.depends('customer_need_line_ids', 'customer_need_line_ids.price', 'customer_need_line_ids.cost', 
                 'customer_need_line_ids.reference', 'customer_need_line_ids.quantity', 'analysis_reference')
    def _compute_analysis_prices(self):
        for lead in self:
            price = 0.0
            cost = 0.0
            
            # Use the analysis_reference field (set by wizard) instead of context
            ref = lead.analysis_reference
            
            if ref:
                # Filter lines for this lead that match the analyzed part number
                matching_lines = lead.customer_need_line_ids.filtered(lambda l: l.reference == ref)
                if matching_lines:
                    # Calculate unit prices (price/quantity, cost/quantity)
                    # Ignore zero values to keep average accurate
                    total_unit_cost = 0.0
                    total_unit_price = 0.0
                    cost_count = 0
                    price_count = 0

                    for line in matching_lines:
                        quantity = line.quantity if hasattr(line, 'quantity') and line.quantity else 1
                        if quantity > 0:
                            # Only include non-zero costs
                            if line.cost and line.cost > 0:
                                total_unit_cost += line.cost / quantity
                                cost_count += 1
                            
                            # Only include non-zero prices
                            if line.price and line.price > 0:
                                total_unit_price += line.price / quantity
                                price_count += 1

                    price = total_unit_price / price_count if price_count > 0 else 0.0
                    cost = total_unit_cost / cost_count if cost_count > 0 else 0.0
            
            lead.analysis_selling_price = price
            lead.analysis_cost_price = cost