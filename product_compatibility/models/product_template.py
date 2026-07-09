from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    # حقول الاستيراد المؤقتة
    car_brand = fields.Char(string='(Import) Car Brand')
    car_model = fields.Char(string='(Import) Car Model')
    engine = fields.Char(string='(Import) Car Engine')
    year = fields.Char(string='(Import) Car Year')
    fuel_type = fields.Char(string='(Import) Car Fuel Type')
    quantity = fields.Float(string='(Import) Quantity', default=0.0)
    
    # علاقة التوافق
    compatibility_ids = fields.One2many(
        'product.compatibility',
        'product_template_id',
        string='Car Compatibility'
    )
    
    # إضافة فئة المنتج المخصصة
    custom_category_id = fields.Many2one(
        'product.custom.category',
        string='Custom Category',
        help="Custom product category for better organization"
    )

    @api.model
    def _get_or_create_car_objects(self, compat_vals):
        """إنشاء أو العثور على كائنات السيارة"""
        CarBrand = self.env['car.brand']
        CarModel = self.env['car.model']
        CarEngine = self.env['car.engine']
        
        brand_name = compat_vals.get('car_brand', '').strip()
        model_name = compat_vals.get('car_model', '').strip()
        engine_name = compat_vals.get('engine', '').strip()
        year_str = compat_vals.get('year', '').strip()
        
        brand = CarBrand.search([('name', '=', brand_name)], limit=1)
        if not brand and brand_name:
            brand = CarBrand.create({'name': brand_name})
        
        model = CarModel.search([('name', '=', model_name), ('brand_id', '=', brand.id)], limit=1)
        if not model and model_name and brand:
            model = CarModel.create({'name': model_name, 'brand_id': brand.id})
        
        engine = CarEngine.search([('name', '=', engine_name)], limit=1)
        if not engine and engine_name:
            # تحديد نوع الوقود بناءً على اسم المحرك أو القيمة المرسلة
            fuel_type = compat_vals.get('fuel_type', 'petrol')
            if fuel_type not in ['petrol', 'diesel', 'electric', 'hybrid']:
                fuel_type = 'petrol'
            engine = CarEngine.create({
                'name': engine_name,
                'fuel_type': fuel_type
            })
        
        return brand, model, engine, year_str

    def _update_product_quantity(self, quantity):
        """تحديث كمية المنتج"""
        if quantity is None:
            return
        
        try:
            inventory_quantity = float(quantity)
            for product_template in self:
                product_variant = product_template.product_variant_id
                if not product_variant:
                    _logger.warning("Skipping quantity update for product without variants: %s", product_template.name)
                    continue
                
                # البحث عن المستودع الافتراضي
                warehouse = self.env['stock.location'].search([
                    ('usage', '=', 'internal'),
                    ('company_id', '=', self.env.company.id)
                ], limit=1)
                
                if warehouse:
                    self.env['stock.quant']._update_available_quantity(
                        product_variant,
                        warehouse,
                        inventory_quantity
                    )
                else:
                    _logger.warning("No internal location found for quantity update")
                    
        except (ValueError, TypeError) as e:
            _logger.warning("Invalid quantity format for product %s: %s. Error: %s", self.name, quantity, e)

    @api.model_create_multi
    def create(self, vals_list):
        """إنشاء المنتجات مع معالجة التوافق والكميات"""
        # تجميع البيانات حسب default_code
        grouped_data = {}
        ordered_codes = []
        
        for vals in vals_list:
            default_code = vals.get('default_code')
            if not default_code:
                continue
                
            if default_code not in grouped_data:
                ordered_codes.append(default_code)
                grouped_data[default_code] = {
                    'core_data': vals.copy(),
                    'compat_data': []
                }
            
            # استخراج بيانات التوافق
            compat_vals = {
                'car_brand': vals.get('car_brand'),
                'car_model': vals.get('car_model'),
                'engine': vals.get('engine'),
                'year': vals.get('year'),
                'fuel_type': vals.get('fuel_type'),
            }
            
            if any(compat_vals.values()):
                grouped_data[default_code]['compat_data'].append(compat_vals)
        
        if not grouped_data:
            return super().create(vals_list)
        
        # التحقق من المنتجات الموجودة
        existing_products = self.search([('default_code', 'in', ordered_codes)])
        existing_codes = {p.default_code: p for p in existing_products}
        
        # إنشاء المنتجات الجديدة فقط
        new_product_vals = []
        for code in ordered_codes:
            if code not in existing_codes:
                new_product_vals.append(grouped_data[code]['core_data'])
        
        new_records = self.env['product.template']
        if new_product_vals:
            new_records = super().create(new_product_vals)
        
        # دمج المنتجات الجديدة والموجودة
        all_products = existing_products | new_records
        record_map = {rec.default_code: rec for rec in all_products}
        
        # إضافة بيانات التوافق
        compat_vals_list = []
        for code, record in record_map.items():
            if code in grouped_data:
                for compat_data in grouped_data[code]['compat_data']:
                    brand, model, engine, year_str = self._get_or_create_car_objects(compat_data)
                    
                    if brand and model and engine:
                        # التحقق من عدم وجود التوافق مسبقاً
                        existing_compat = self.env['product.compatibility'].search([
                            ('product_template_id', '=', record.id),
                            ('brand_id', '=', brand.id),
                            ('model_id', '=', model.id),
                            ('engine_id', '=', engine.id),
                        ], limit=1)
                        
                        if not existing_compat:
                            compat_vals_list.append({
                                'product_template_id': record.id,
                                'brand_id': brand.id,
                                'model_id': model.id,
                                'engine_id': engine.id,
                                'year': year_str,
                                'fuel_type': compat_data.get('fuel_type'),
                            })
        
        if compat_vals_list:
            self.env['product.compatibility'].create(compat_vals_list)
        
        # تحديث الكميات
        for code, record in record_map.items():
            if code in grouped_data:
                quantity = grouped_data[code]['core_data'].get('quantity')
                if quantity:
                    record._update_product_quantity(quantity)
        
        return new_records if new_product_vals else all_products

    def write(self, vals):
        """تحديث المنتجات مع معالجة التوافق"""
        res = super().write(vals)
        
        # معالجة حقول التوافق
        compat_fields = ['car_brand', 'car_model', 'engine', 'year', 'fuel_type']
        
        for record in self:
            if any(field in vals for field in compat_fields):
                compat_vals = {
                    'car_brand': vals.get('car_brand'),
                    'car_model': vals.get('car_model'),
                    'engine': vals.get('engine'),
                    'year': vals.get('year'),
                    'fuel_type': vals.get('fuel_type'),
                }
                
                brand, model, engine, year_str = self._get_or_create_car_objects(compat_vals)
                
                if brand and model and engine:
                    # التحقق من عدم وجود التوافق مسبقاً
                    existing_compat = self.env['product.compatibility'].search([
                        ('product_template_id', '=', record.id),
                        ('brand_id', '=', brand.id),
                        ('model_id', '=', model.id),
                        ('engine_id', '=', engine.id),
                    ], limit=1)
                    
                    if not existing_compat:
                        self.env['product.compatibility'].create({
                            'product_template_id': record.id,
                            'brand_id': brand.id,
                            'model_id': model.id,
                            'engine_id': engine.id,
                            'year': year_str,
                            'fuel_type': vals.get('fuel_type'),
                        })
            
            # تحديث الكمية
            if 'quantity' in vals:
                record._update_product_quantity(vals.get('quantity'))
        
        return res