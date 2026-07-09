from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class ProductImport(models.Model):
    _inherit = 'product.template'

    car_brand = fields.Char(string='(Import) Car Brand')
    car_model = fields.Char(string='(Import) Car Model')
    engine = fields.Char(string='(Import) Car Engine')
    year = fields.Char(string='(Import) Car Year')
    fuel_type = fields.Char(string='(Import) Car Fuel Type')
    @api.model
    def load(self, fields, data):
        grouped_data = {}
        core_fields = ['name', 'list_price', 'barcode', 'type']
        for i, row in enumerate(data):
            row_dict = dict(zip(fields, row))
            default_code = row_dict.get('default_code')
            if not default_code:
                continue
            if default_code not in grouped_data:
                grouped_data[default_code] = {'rows': [], 'core_data': {k: row_dict.get(k) for k in core_fields}}
            for field in core_fields:
                if row_dict.get(field) != grouped_data[default_code]['core_data'].get(field):
                    raise UserError(_(
                        "Data inconsistency for product with Internal Reference '%(code)s'. "
                        "Field '%(field)s' has different values ('%(val1)s' vs '%(val2)s') in your file. "
                        "Please ensure all rows for the same product have identical core data."
                    ) % {
                        'code': default_code,
                        'field': field,
                        'val1': grouped_data[default_code]['core_data'].get(field),
                        'val2': row_dict.get(field),
                    })
            grouped_data[default_code]['rows'].append(row_dict)
        all_codes_in_file = list(grouped_data.keys())
        existing_products = self.search([('default_code', 'in', all_codes_in_file)])
        existing_codes = set(existing_products.mapped('default_code'))
        new_product_rows_data = []
        for code in grouped_data:
            if code not in existing_codes:
                first_row_dict = grouped_data[code]['rows'][0]
                new_product_rows_data.append([first_row_dict.get(f) for f in fields])
        result = {'ids': [], 'messages': [], 'nextrow': len(data)}
        if new_product_rows_data:
            result = super(ProductImport, self).load(fields, new_product_rows_data)
        products_to_update = self.search([('default_code', 'in', all_codes_in_file)])
        product_map = {p.default_code: p for p in products_to_update}
        for default_code, product in product_map.items():
            if default_code in grouped_data:
                for row_dict in grouped_data[default_code]['rows']:
                    self._create_compatibility_from_vals(product, row_dict)
        final_ids = result.get('ids', []) + existing_products.ids
        result['ids'] = list(set(final_ids))
        return result
    def _create_compatibility_from_vals(self, product, compat_vals):
        product.ensure_one()
        brand_name = compat_vals.get('car_brand')
        model_name = compat_vals.get('car_model')
        engine_name = compat_vals.get('engine')
        year_str = compat_vals.get('year')
        fuel_type = compat_vals.get('fuel_type', '').lower()
        if not all([brand_name, model_name, engine_name, year_str]):
            return
        try:
            year = int(year_str)
        except (ValueError, TypeError):
            return
        brand = self.env['car.brand'].search([('name', '=', brand_name)], limit=1)
        if not brand: return
        model = self.env['car.model'].search([('name', '=', model_name), ('brand_id', '=', brand.id)], limit=1)
        if not model: return
        engine = self.env['car.engine'].search([('name', '=', engine_name)], limit=1)
        if not engine: return
        existing_compat = self.env['product.compatibility'].search([
            ('product_template_id', '=', product.id), ('brand_id', '=', brand.id),
            ('model_id', '=', model.id), ('engine_id', '=', engine.id),
        ], limit=1)
        if not existing_compat:
            self.env['product.compatibility'].create({
                'product_template_id': product.id, 'brand_id': brand.id,
                'model_id': model.id, 'engine_id': engine.id,
                'year': year, 'fuel_type': fuel_type,
            })