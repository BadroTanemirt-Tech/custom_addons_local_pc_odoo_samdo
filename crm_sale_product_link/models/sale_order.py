from odoo import api, fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    selected_customer_car_id = fields.Many2one(
        'customer.car',
        string='Customer Car',
        domain="[('partner_id', '=', partner_id)]"
    )
    customer_contact_source = fields.Many2one(
        related='partner_id.contact_source',
        string='Customer Source',
        store=True,
        readonly=True
    )

    @api.onchange('partner_id')
    def _onchange_partner_id_reset_car(self):
        self.selected_customer_car_id = False

    @api.onchange('opportunity_id')
    def _onchange_opportunity_id_car(self):
        if self.opportunity_id and self.opportunity_id.selected_customer_car_id:
            self.selected_customer_car_id = self.opportunity_id.selected_customer_car_id

    def _prepare_invoice(self):
        invoice_vals = super()._prepare_invoice()
        if self.selected_customer_car_id:
            invoice_vals['selected_customer_car_id'] = self.selected_customer_car_id.id
        return invoice_vals

    def action_confirm(self):
        res = super().action_confirm()
        for order in self:
            if order.opportunity_id and order.state == 'sale' and not self.env.context.get('skip_opportunity_win'):
                order.opportunity_id._mark_opportunity_as_won()
        return res

    def action_open_reporting_proposal_wizard(self):
        self.ensure_one()
        if not self.opportunity_id:
            return super().action_quotation_send()
        return {
            'name': _('Generate Customer Proposal'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.proposal.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_id': self.opportunity_id.id,
                'active_model': 'crm.lead',
                'default_lead_id': self.opportunity_id.id,
                'default_sale_order_id': self.id,
                'report_source': 'sale',
            },
        }

    def action_open_reporting_invoice_wizard(self):
        self.ensure_one()
        if not self.opportunity_id:
            return False
        return {
            'name': _('Download Invoice'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.invoice.download.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'active_id': self.opportunity_id.id,
                'active_model': 'crm.lead',
                'default_lead_id': self.opportunity_id.id,
                'default_sale_order_id': self.id,
                'report_source': 'sale',
            },
        }

    def action_quotation_send(self):
        if self.env.context.get('proforma') and len(self) == 1 and self.opportunity_id:
            return self.action_open_reporting_proposal_wizard()
        return super().action_quotation_send()

    def action_open_related_opportunity(self):
        self.ensure_one()
        if not self.opportunity_id:
            return False
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'crm.lead',
            'view_mode': 'form',
            'res_id': self.opportunity_id.id,
            'target': 'current',
        }
