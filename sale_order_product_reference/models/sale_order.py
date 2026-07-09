from odoo import api, fields, models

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
        invoice_vals = super(SaleOrder, self)._prepare_invoice()
        if self.selected_customer_car_id:
            invoice_vals['selected_customer_car_id'] = self.selected_customer_car_id.id
        return invoice_vals