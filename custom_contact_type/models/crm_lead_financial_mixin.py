from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class CRMLeadFinancialMixin(models.AbstractModel):
    _name = 'crm.lead.financial.mixin'
    _description = 'CRM Lead Financial Mixin'

    company_currency = fields.Many2one('res.currency', string='Company Currency', readonly=True)
    expected_revenue = fields.Monetary(string='Expected Revenue', compute='_compute_revenue_and_cost_from_lines', readonly=True, store=True, currency_field='company_currency', tracking=True)
    expected_cost = fields.Monetary(string='Expected Cost', compute='_compute_revenue_and_cost_from_lines', readonly=True, store=True, currency_field='company_currency')
    opportunity_discount_amount = fields.Monetary(string='Discount Amount', compute='_compute_opportunity_discount_amount', store=True, readonly=True, currency_field='company_currency')
    expected_revenue_after_discount = fields.Monetary(string='Expected Revenue (After Discount)', compute='_compute_revenue_after_discount', store=True, readonly=True, currency_field='company_currency')
    
    discount_type = fields.Selection([
        ('off', 'OFF (No Discount)'),
        ('percentage', 'Percentage Discount'),
        ('fixed', 'Fixed Amount Discount (on total)'),
        ('line', 'Discount one by one product'),
    ], string='Discount Type', default='off', copy=False)
    discount_percentage = fields.Float(string='Discount %', default=0.0)
    discount_fixed_amount = fields.Monetary(string='Fixed Discount Amount (Total)', currency_field='company_currency', default=0.0)

    # ==================== INVOICE & PROPOSAL TRACKING ====================
    invoice_generated = fields.Boolean(string="Invoice Generated", default=False, copy=False)
    last_invoice_attachment_id = fields.Many2one('ir.attachment', string="Last Invoice Attachment", copy=False)
    base_invoice_number = fields.Char(string="Base Invoice Number", copy=False) 
    invoice_count_smart = fields.Integer(string="Invoices Count", compute='_compute_invoice_count_smart')
    
    proposal_count_smart = fields.Integer(string="Proposals Count", compute='_compute_proposal_count_smart')
    

    @api.depends('customer_need_line_ids.price', 'customer_need_line_ids.cost', 'customer_need_line_ids.quantity', 'customer_need_line_ids.price_after_discount', 'discount_type', 'opportunity_discount_amount')
    def _compute_revenue_and_cost_from_lines(self):
        for lead in self:
            lead.expected_cost = sum(line.cost * line.quantity for line in lead.customer_need_line_ids)
            base_total = sum(line.price * line.quantity for line in lead.customer_need_line_ids)
            if lead.discount_type == 'line':
                lead.expected_revenue = sum(line.price_after_discount for line in lead.customer_need_line_ids)
            else:
                lead.expected_revenue = base_total

    @api.depends('customer_need_line_ids.price', 'customer_need_line_ids.quantity', 'customer_need_line_ids.price_after_discount', 'discount_type', 'discount_percentage', 'discount_fixed_amount')
    def _compute_opportunity_discount_amount(self):
        for lead in self:
            base_total = sum(line.price * line.quantity for line in lead.customer_need_line_ids)
            discount_type = lead.discount_type or 'off'
            discount_amount = 0.0
            if discount_type == 'percentage':
                discount_amount = base_total * (lead.discount_percentage or 0.0) / 100.0
            elif discount_type == 'fixed':
                discount_amount = min(lead.discount_fixed_amount or 0.0, base_total)
            elif discount_type == 'line':
                final_price_total = sum(line.price_after_discount for line in lead.customer_need_line_ids)
                discount_amount = base_total - final_price_total
            lead.opportunity_discount_amount = max(0.0, discount_amount)

    @api.depends('customer_need_line_ids.price', 'customer_need_line_ids.quantity', 'opportunity_discount_amount')
    def _compute_revenue_after_discount(self):
        for lead in self:
            base_total = sum(line.price * line.quantity for line in lead.customer_need_line_ids)
            lead.expected_revenue_after_discount = max(0.0, base_total - (lead.opportunity_discount_amount or 0.0))


    def _compute_invoice_count_smart(self):
        for lead in self:
            domain = [('move_type', '=', 'out_invoice')]
            if hasattr(lead, 'sale_order_ids') and lead.sale_order_ids:
                domain.append(('invoice_origin', 'in', lead.sale_order_ids.mapped('name')))
            else:
                domain.append(('invoice_origin', '=', lead.name))
            lead.invoice_count_smart = self.env['account.move'].search_count(domain)

    # ==================== ACTIONS = [] ====================


    def action_view_smart_invoices(self):
        self.ensure_one()
        domain = [('move_type', '=', 'out_invoice')]
        if hasattr(self, 'sale_order_ids') and self.sale_order_ids:
            domain.append(('invoice_origin', 'in', self.sale_order_ids.mapped('name')))
        else:
            domain.append(('invoice_origin', '=', self.name))
        return {
            'name': _('Invoices'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'default_move_type': 'out_invoice', 'default_partner_id': self.partner_id.id},
        }

    def action_view_temporary_invoices(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Invoices'),
            'res_model': 'crm.temporary.invoice',
            'view_mode': 'list,form',
            'domain': [('opportunity_id', '=', self.id)],
            'context': {'default_opportunity_id': self.id, 'default_salesperson_id': self.env.user.id},
        }


    @api.constrains('discount_percentage', 'discount_fixed_amount')
    def _check_discount_values(self):
        for lead in self:
            if lead.discount_percentage < 0.0 or lead.discount_percentage > 100.0:
                raise ValidationError(_("Discount % must be between 0 and 100."))
            if lead.discount_fixed_amount < 0.0:
                raise ValidationError(_("Fixed discount amount must be >= 0."))