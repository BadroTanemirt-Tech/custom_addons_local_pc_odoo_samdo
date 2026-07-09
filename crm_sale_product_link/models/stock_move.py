from odoo import fields, models, api

class StockMove(models.Model):
    _inherit = 'stock.move'
    product_internal_reference = fields.Char(
        string='Product Reference',
        help="Internal reference from the purchase order line."
    )
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('sale_line_id'):
                sale_line = self.env['sale.order.line'].browse(vals['sale_line_id'])
                if sale_line and sale_line.product_internal_reference:
                    vals['product_internal_reference'] = sale_line.product_internal_reference
        return super(StockMove, self).create(vals_list)