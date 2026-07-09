from odoo import models, fields, api, _


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    product_internal_reference = fields.Char(string='Reference')
    selected_customer_car_id = fields.Many2one(
        'customer.car',
        string="Related Car",
        domain="[('partner_id', '=', order_id.partner_id)]"
    )
    epc = fields.Char(string='EPC')
    fixed_discount = fields.Float(string='Fixed Discount', digits='Discount', default=0.0)

    # --- Snapshot fields copied from crm.lead's customer_need_line_ids ---
    # These mirror customer.need.line so that invoice/proposal PDF generation
    # can later read sale.order.line directly without needing the opportunity.
    cost = fields.Float(string='Cost')
    spare_name = fields.Char(string='Spare Part Name')
    nature_of_the_part = fields.Char(string='Nature of Part', help="Snapshot text, copied as display value.")
    car_brand_name = fields.Char(string='Car Brand')
    car_model_name = fields.Char(string='Car Model')
    car_chassis = fields.Char(string='Chassis / VIN')
    expected_delivery_date = fields.Selection([
        ('custom', 'Custom'),
        ('3hours', '3 Hours after confirm.'),
        ('in_stock', 'In Stock.'),
        ('1_wd', '1 W/D after confirm.'),
        ('2_wd', '2 W/D after confirm.'),
        ('3_wd', '3 W/D after confirm.'),
        ('5_wd', '5 W/D after confirm.'),
        ('7_12_wd', '7-12 W/D after confirm.'),
        ('20_wd', '20 W/D after confirm.'),
        ('30_wd', '30 W/D after confirm.'),
    ], string='Expected Delivery')

    @api.onchange('product_id')
    def _onchange_product_id_set_internal_ref(self):
        if self.product_id:
            self.product_internal_reference = self.product_id.default_code or ''
        else:
            self.product_internal_reference = False

    @api.onchange('product_internal_reference')
    def _onchange_product_internal_reference(self):
        if not self.product_internal_reference:
            return
        term = self.product_internal_reference.strip()
        if not term:
            return
        products = self.env['product.product'].search([
            '|', '|', '|',
            ('default_code', '=ilike', f'{term}%'),
            ('barcode', '=ilike', f'{term}%'),
            ('car_compatibility', '=ilike', f'{term}%'),
            ('name', '=ilike', f'{term}%')
        ], limit=6)
        if len(products) == 1:
            self._apply_product(products[0])
        elif len(products) > 1:
            return self._show_multiple_products_warning(products, term)
        else:
            return {
                'warning': {
                    'title': _('Product Not Found'),
                    'message': _("No product found with reference '%s'") % term
                }
            }

    def _apply_product(self, product):
        self.product_id = product
        if product.default_code:
            self.product_internal_reference = product.default_code

    def _show_multiple_products_warning(self, products, term):
        product_list = '\n'.join(
            f"- {p.display_name} ({p.default_code or 'No Code'})"
            for p in products[:5]
        )
        if len(products) > 5:
            product_list += '\n...'
        return {
            'warning': {
                'title': _('Multiple Products Found'),
                'message': _(
                    "Multiple products match '%(term)s':\n%(list)s\n\n"
                    "Please be more specific."
                ) % {'term': term, 'list': product_list}
            }
        }
