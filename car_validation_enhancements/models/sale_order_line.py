from odoo import models, fields, api, _

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    product_internal_reference = fields.Char(string='Reference')
    selected_customer_car_id = fields.Many2one(
        'customer.car',
        string="Related Car",
        domain="[('partner_id', '=', order_id.partner_id)]"
    )
    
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
            '|',
            ('default_code', '=', term),
            ('barcode', '=', term)
        ], limit=1)
        
        if products:
            self._apply_product(products[0])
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
    
    @api.onchange('product_id', 'product_uom_qty')
    def _onchange_check_stock_availability(self):
        if not self.product_id or not self.product_id.type in ['product', 'consu']:
            return
        
        if self.product_uom_qty <= 0:
            return
        
        warehouse = self.order_id.warehouse_id
        if not warehouse:
            warehouse = self.env['stock.warehouse'].search([
                ('company_id', '=', self.company_id.id)
            ], limit=1)
        
        if not warehouse:
            return
        
        available_qty = self.product_id.with_context(
            warehouse=warehouse.id
        ).virtual_available
        
        if self.product_uom_qty > available_qty:
            return {
                'warning': {
                    'title': _('Stock Warning'),
                    'message': _(
                        "Requested quantity: %(quantity)s %(uom)s\n"
                        "Available quantity: %(available)s %(uom)s\n"
                        "Product: %(product)s\n"
                        "Warehouse: %(warehouse)s"
                    ) % {
                        'quantity': self.product_uom_qty,
                        'uom': self.product_uom.name,
                        'product': self.product_id.name,
                        'available': available_qty,
                        'warehouse': warehouse.name
                    },
                }
            }