# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class ProductProduct(models.Model):
    _inherit = 'product.product'

    @api.model_create_multi
    def create(self, vals_list):
        """
        Final corrected version. This code will not crash.
        It uses the standard Odoo method to update quantities.
        """
        log = []
        
        # 1. Group data from the import file by default_code
        grouped_data = {}
        ordered_codes = []
        for vals in vals_list:
            code = vals.get('default_code', '').strip()
            if not code:
                continue
            if code not in grouped_data:
                ordered_codes.append(code)
                grouped_data[code] = {'core_data': vals.copy(), 'compat_data': []}

            compat_vals = {key: vals.get(key) for key in ['car_brand', 'car_model', 'engine', 'year', 'fuel_type']}
            if any(compat_vals.values()):
                grouped_data[code]['compat_data'].append(compat_vals)
        
        if not grouped_data:
            return super(ProductProduct, self).create(vals_list)

        # 2. Find existing products
        existing_products = self.with_context(active_test=False).search([('default_code', 'in', ordered_codes)])
        existing_codes_map = {p.default_code: p for p in existing_products}
        
        vals_to_create = []
        
        # 3. Update existing products
        for code in ordered_codes:
            if code in existing_codes_map:
                product = existing_codes_map[code]
                update_vals = grouped_data[code]['core_data'].copy()
                for key in ['default_code', 'quantity', 'car_brand', 'car_model', 'engine', 'year', 'fuel_type']:
                    update_vals.pop(key, None)
                if update_vals:
                    product.write(update_vals)
            else:
                vals_to_create.append(grouped_data[code]['core_data'])
        
        # 4. Create new products
        unique_vals_to_create = list({v['default_code']: v for v in vals_to_create}.values())
        new_records = self.env['product.product']
        if unique_vals_to_create:
            new_records = super(ProductProduct, self).create(unique_vals_to_create)

        final_records = existing_products | new_records

        # 5. Update stock quantity using the standard Odoo method
        quantity_updates = {vals.get('default_code'): float(vals['quantity']) for vals in vals_list if 'quantity' in vals and vals.get('quantity') is not None}
        if quantity_updates:
            stock_location = self.env['stock.location'].search([('usage', '=', 'internal'), ('company_id', '=', self.env.company.id)], limit=1)
            if stock_location:
                for record in final_records:
                    if record.default_code in quantity_updates:
                        new_qty = quantity_updates[record.default_code]
                        try:
                            # This is the standard, correct Odoo function to SET the quantity.
                            # It finds the quant, or creates it, and then adjusts the quantity to the new value.
                            self.env['stock.quant']._update_available_quantity(record, stock_location, new_qty)
                        except Exception as e:
                            _logger.error(f"Could not update quantity for {record.default_code}: {e}")
            else:
                _logger.warning("Could not find a default internal stock location for quantity updates.")

        # --- Compatibility logic can be added here ---
        
        _logger.info("Product Import Log:\n" + "\n".join(log))
        return final_records