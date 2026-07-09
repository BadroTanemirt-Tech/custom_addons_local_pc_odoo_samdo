import logging
from odoo import models, api, fields
from odoo.exceptions import ValidationError
_logger = logging.getLogger(__name__)

class ProductProduct(models.Model):
    _inherit = 'product.product'
    
    # إزالة القيد الفريد من default_code لأنه يسبب مشاكل في الاستيراد
    # سنتعامل مع هذا منطقياً في الكود
    
    _sql_indexes = [
        ('product_product_default_code_idx', 'default_code'),
        ('product_product_barcode_idx', 'barcode'),
        ('product_product_car_compatibility_idx', 'car_compatibility'),
    ]
    
    car_compatibility = fields.Char(
        string='Car Compatibility (Search)',
        help="List of car makes/models this product is compatible with"
    )
    
    @api.model
    def _name_search(self, name='', args=None, operator='ilike', limit=100, order=None):
        args = args or []
        domain = []
        if name:
            domain = ['|', '|', '|',
                ('name', operator, name),
                ('default_code', operator, name),
                ('barcode', operator, name),
                ('car_compatibility', operator, name)
            ]
        return super()._name_search(name, args + domain, operator, limit, order)
    
    @api.model
    def get_reference_suggestions(self, typed_value, limit=10):
        if not typed_value:
            return []
        
        search_term = typed_value.strip()
        if not search_term:
            return []
        
        domain = [
            ('default_code', '!=', False),
            '|', '|',
            ('default_code', 'ilike', search_term + '%'),
            ('barcode', 'ilike', search_term + '%'),
            ('car_compatibility', 'ilike', search_term + '%')
        ]
        
        products = self.search_read(
            domain,
            fields=['default_code', 'display_name', 'car_compatibility'],
            limit=limit,
            order='default_code ASC'
        )
        
        return products
    
    @api.constrains('default_code')
    def _check_default_code_unique(self):
        """التحقق من فرادة default_code بطريقة مرنة"""
        for product in self:
            if product.default_code:
                duplicate = self.search([
                    ('default_code', '=', product.default_code),
                    ('id', '!=', product.id)
                ], limit=1)
                if duplicate:
                    raise ValidationError(
                        f"Internal Reference '{product.default_code}' already exists for product '{duplicate.name}'. "
                        f"Each product must have a unique reference."
                    )
    
    @api.model_create_multi
    def create(self, vals_list):
        """إنشاء المنتجات مع معالجة محسنة للاستيراد"""
        # تجميع البيانات حسب default_code
        grouped_data = {}
        ordered_codes = []
        
        for vals in vals_list:
            code = vals.get('default_code', '').strip()
            if not code:
                continue
                
            if code not in grouped_data:
                ordered_codes.append(code)
                grouped_data[code] = {
                    'core_data': vals.copy(),
                    'compat_data': []
                }
            
            # استخراج بيانات التوافق
            compat_vals = {
                key: vals.get(key) for key in 
                ['car_brand', 'car_model', 'engine', 'year', 'fuel_type']
            }
            if any(compat_vals.values()):
                grouped_data[code]['compat_data'].append(compat_vals)
        
        if not grouped_data:
            return super().create(vals_list)
        
        # البحث عن المنتجات الموجودة
        existing_products = self.with_context(active_test=False).search([
            ('default_code', 'in', ordered_codes)
        ])
        existing_codes_map = {p.default_code: p for p in existing_products}
        
        # تحديث المنتجات الموجودة
        vals_to_create = []
        for code in ordered_codes:
            if code in existing_codes_map:
                product = existing_codes_map[code]
                update_vals = grouped_data[code]['core_data'].copy()
                
                # إزالة الحقول التي لا يجب تحديثها
                for key in ['default_code', 'quantity', 'car_brand', 'car_model', 'engine', 'year', 'fuel_type']:
                    update_vals.pop(key, None)
                
                if update_vals:
                    product.write(update_vals)
            else:
                vals_to_create.append(grouped_data[code]['core_data'])
        
        # إنشاء المنتجات الجديدة
        new_records = self.env['product.product']
        if vals_to_create:
            # إزالة التكرارات
            unique_vals_to_create = list({
                v['default_code']: v for v in vals_to_create
            }.values())
            new_records = super().create(unique_vals_to_create)
        
        final_records = existing_products | new_records
        
        # تحديث الكميات
        quantity_updates = {
            vals.get('default_code'): float(vals['quantity']) 
            for vals in vals_list 
            if 'quantity' in vals and vals.get('quantity') is not None
        }
        
        if quantity_updates:
            stock_location = self.env['stock.location'].search([
                ('usage', '=', 'internal'),
                ('company_id', '=', self.env.company.id)
            ], limit=1)
            
            if stock_location:
                for record in final_records:
                    if record.default_code in quantity_updates:
                        new_qty = quantity_updates[record.default_code]
                        try:
                            self.env['stock.quant']._update_available_quantity(
                                record, stock_location, new_qty
                            )
                        except Exception as e:
                            _logger.error(f"Could not update quantity for {record.default_code}: {e}")
        
        return final_records
    

    def _compute_display_name(self):
        super()._compute_display_name()
        
        if self.env.context.get('show_only_default_code'):
            for product in self:
                if product.default_code:
                    product.display_name = product.default_code    