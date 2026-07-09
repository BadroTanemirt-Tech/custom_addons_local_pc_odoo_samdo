from odoo import api, fields, models

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'
    product_internal_reference = fields.Char(
        string='References',
        related='product_id.default_code',
        store=True,
        readonly=True,
        help="Product reference from inventory"
    )
    @api.onchange('product_id')
    def _onchange_product_id(self):
        if not self.product_id:
            return 
        self.product_uom = self.product_id.uom_id
        self.product_uom_qty = 1.0
        self.name = self.product_id.get_product_multiline_description_sale()
        self.product_reference = self.product_id.default_code
        if not self.order_id.pricelist_id:
            return
        product = self.product_id.with_context(
            lang=self.order_id.partner_id.lang,
            partner=self.order_id.partner_id,
            quantity=self.product_uom_qty,
            uom=self.product_uom.id,
            company=self.company_id,
        )
        self.price_unit = product._get_tax_included_unit_price(
            self.company_id,
            self.order_id.currency_id,
            self.order_id.date_order,
            'sale',
            fiscal_position=self.order_id.fiscal_position_id,
            product_price_unit=self._get_display_price(product),
            product_currency=self.order_id.currency_id
        )
    @api.onchange('product_reference')
    def _onchange_product_reference(self):
        if self.product_reference:
            product = self.env['product.product'].search([
                ('default_code', '=', self.product_reference)
            ], limit=1)
            if product:
                self.product_id = product.id
    def _prepare_invoice_line(self, **optional_values):
        self.ensure_one()
        res = {
            'sequence': self.sequence,
            'name': self.name,
            'product_id': self.product_id.id,
            'product_uom_id': self.product_uom.id,
            'quantity': self.qty_to_invoice,
            'discount': self.discount,
            'price_unit': self.price_unit,
            'tax_ids': [(6, 0, self.tax_id.ids)],
            'sale_line_ids': [(4, self.id)],
            'product_reference': self.product_reference,
        }
        if self.display_type:
            res['display_type'] = self.display_type
        if optional_values:
            res.update(optional_values)     
        return res