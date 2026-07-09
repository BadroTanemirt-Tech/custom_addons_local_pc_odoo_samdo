from odoo import models, fields, api, _
from odoo.tools.float_utils import float_round

class PurchaseOrderLine(models.Model):
    _inherit = 'purchase.order.line'
    target_price = fields.Float(string='Target Price',help='Informational field for supplier target pricing. Does not change the standard unit price logic.')
    landed_cost = fields.Monetary(
        string='Landed Cost',
        currency_field='currency_id',
        compute='_compute_line_landed_cost',
        store=False,
        help='Estimated landed cost allocated to this line (informational).'
    )
    product_internal_reference_id = fields.Many2one(
        'product.product',
        string='Reference',
        domain=[('default_code', '!=', False), ('purchase_ok', '=', True)],
        ondelete='restrict',
        help="Select a product by internal reference (default_code)."
    )

    @api.onchange('product_id')
    def _onchange_product_id_update_reference(self):
        if self.product_id and self.product_id.default_code:
            self.product_internal_reference_id = self.product_id
        else:
            self.product_internal_reference_id = False

    @api.onchange('product_internal_reference_id')
    def _onchange_product_internal_reference_find_product(self):
        if self.product_internal_reference_id:
            self.product_id = self.product_internal_reference_id
            self.onchange_product_id()

    def _get_stock_move_price_unit(self):
        """Override to use manual exchange rate when converting to company currency."""
        self.ensure_one()
        order = self.order_id
        if not order.manual_currency_rate or order.currency_id == order.company_id.currency_id:
            return super()._get_stock_move_price_unit()

        price_unit = self.price_unit
        if self.taxes_id:
            qty = self.product_qty or 1
            price_unit = self.taxes_id.compute_all(
                price_unit,
                currency=self.order_id.currency_id,
                quantity=qty,
                product=self.product_id,
                partner=self.order_id.partner_id,
                rounding_method='round_globally',
            )['total_void']
            price_unit = price_unit / qty
        if self.product_uom.id != self.product_id.uom_id.id:
            price_unit *= self.product_uom.factor / self.product_id.uom_id.factor
        price_unit = price_unit * order.manual_currency_rate
        price_unit_prec = self.env['decimal.precision'].precision_get('Product Price')
        return float_round(price_unit, precision_digits=price_unit_prec)
    
    def _prepare_stock_move_vals(self, picking, price_unit, product_uom_qty, product_uom):
        vals = super()._prepare_stock_move_vals(picking, price_unit, product_uom_qty, product_uom)
        if self.product_internal_reference_id:
            vals['product_internal_reference'] = self.product_internal_reference_id.default_code
        return vals

    @api.depends('price_subtotal', 'product_qty', 'order_id.import_freight_cost',
                 'order_id.import_customs_percentage', 'order_id.import_vat_percentage',
                 'order_id.import_exchange_rate')
    def _compute_line_landed_cost(self):
        for line in self:
            order = line.order_id
            base = float(order.amount_untaxed or 0.0)
            line_base = float(line.price_subtotal or 0.0)
            total_qty = sum(l.product_qty for l in order.order_line)

            freight = float(order.import_freight_cost or 0.0)
            if order.import_exchange_rate:
                try:
                    freight = freight * float(order.import_exchange_rate)
                except Exception:
                    freight = float(order.import_freight_cost or 0.0)

            # Determine share of freight for this line
            if base:
                share = line_base / base
            elif total_qty:
                share = (line.product_qty or 0.0) / total_qty
            else:
                share = 0.0

            customs_pct = float(order.import_customs_percentage or 0.0) / 100.0
            vat_pct = float(order.import_vat_percentage or 0.0) / 100.0

            customs_amt = line_base * customs_pct
            vat_amt = line_base * vat_pct
            freight_share = freight * share

            line.landed_cost = line_base + freight_share + customs_amt + vat_amt


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def name_get(self):
        if self.env.context.get('purchase_order_line_show_default_code_only'):
            return [(product.id, product.default_code or product.name) for product in self]
        return super().name_get()

