from odoo import api, models, fields
from odoo.tools.float_utils import float_compare, float_is_zero, float_round

class StockMove(models.Model):
    _inherit = 'stock.move'
    
    product_internal_reference = fields.Char(string='Reference Product',help="Internal reference from the purchase order line.")

    def _convert_with_manual_rate(self, amount, from_currency, to_currency, company, date, round=False):
        if self.purchase_line_id and self.purchase_line_id.order_id.manual_currency_rate:
            order = self.purchase_line_id.order_id
            if from_currency == order.currency_id and to_currency == order.company_id.currency_id:
                return amount * order.manual_currency_rate
            if from_currency == order.company_id.currency_id and to_currency == order.currency_id:
                if order.manual_currency_rate:
                    return amount / order.manual_currency_rate
        return from_currency._convert(amount, to_currency, company, date, round=round)

    def _get_price_unit(self):
        self.ensure_one()
        if self._should_ignore_pol_price():
            return super(StockMove, self)._get_price_unit()
        price_unit_prec = self.env['decimal.precision'].precision_get('Product Price')
        line = self.purchase_line_id
        order = line.order_id
        received_qty = self._get_qty_received_without_self()
        if line.product_id.purchase_method == 'purchase' and float_compare(line.qty_invoiced, received_qty, precision_rounding=line.product_uom.rounding) > 0:
            move_layer = line.move_ids.sudo().stock_valuation_layer_ids
            invoiced_layer = line.sudo().invoice_lines.stock_valuation_layer_ids
            convert_date = self._get_currency_convert_date()
            receipt_value = 0
            for layer in move_layer:
                if not layer._should_impact_price_unit_receipt_value():
                    continue
                receipt_value += self._convert_with_manual_rate(
                    layer.value,
                    layer.currency_id,
                    order.currency_id,
                    order.company_id,
                    convert_date,
                    round=False,
                )
            if invoiced_layer:
                receipt_value += sum(
                    invoiced_layer.mapped(
                        lambda l: self._convert_with_manual_rate(
                            l.value,
                            l.currency_id,
                            order.currency_id,
                            order.company_id,
                            l.create_date,
                            round=False,
                        )
                    )
                )
            total_invoiced_value = 0
            invoiced_qty = 0
            for invoice_line in line.sudo().invoice_lines:
                if invoice_line.move_id.state != 'posted':
                    continue
                adjusted_unit_price = invoice_line.price_unit * (1 - (invoice_line.discount / 100)) if invoice_line.discount else invoice_line.price_unit
                if invoice_line.tax_ids:
                    invoice_line_value = invoice_line.tax_ids.compute_all(
                        adjusted_unit_price,
                        currency=invoice_line.currency_id,
                        quantity=invoice_line.quantity,
                        rounding_method="round_globally",
                    )['total_void']
                else:
                    invoice_line_value = adjusted_unit_price * invoice_line.quantity
                total_invoiced_value += self._convert_with_manual_rate(
                    invoice_line_value,
                    invoice_line.currency_id,
                    order.currency_id,
                    order.company_id,
                    invoice_line.move_id.invoice_date,
                    round=False,
                )
                invoiced_qty += invoice_line.product_uom_id._compute_quantity(
                    invoice_line.quantity,
                    line.product_id.uom_id,
                    rounding_method='HALF-UP',
                )
            remaining_value = total_invoiced_value - receipt_value
            remaining_qty = invoiced_qty - line.product_uom._compute_quantity(received_qty, line.product_id.uom_id, rounding_method='HALF-UP')
            has_remaining = (
                not order.currency_id.is_zero(remaining_value)
                and not float_is_zero(remaining_qty, precision_rounding=line.product_id.uom_id.rounding)
            )
            if order.currency_id != order.company_id.currency_id and has_remaining:
                price_unit = remaining_value / remaining_qty
            elif has_remaining:
                price_unit = float_round(remaining_value / remaining_qty, precision_digits=price_unit_prec)
            else:
                price_unit = line._get_gross_price_unit()
        else:
            price_unit = line._get_gross_price_unit()
        if order.currency_id != order.company_id.currency_id:
            price_unit = self._convert_with_manual_rate(
                price_unit,
                order.currency_id,
                order.company_id.currency_id,
                order.company_id,
                self._get_currency_convert_date(),
                round=False,
            )
        if self.product_id.lot_valuated:
            return dict.fromkeys(self.lot_ids, price_unit)
        return {self.env['stock.lot']: price_unit}

    @api.onchange('product_id')
    def _onchange_product_id_update_reference(self):
        if self.product_id:
            self.product_internal_reference = self.product_id.default_code or ''
        else:
            self.product_internal_reference = ''
