from odoo import models, fields, api

class ProductCompatibility(models.Model):
    _name = 'product.compatibility'
    _description = 'Product Car Compatibility'
    _order = 'brand_id, model_id'
    product_template_id = fields.Many2one(
        'product.template', 
        string='Product', 
        required=True, 
        ondelete='cascade'
    )
    brand_id = fields.Many2one(
        'car.brand', 
        string='Car Brand', 
        required=True
    )
    model_id = fields.Many2one(
        'car.model', 
        string='Car Model', 
        required=True,
        domain="[('brand_id', '=', brand_id)]"
    )
    engine_id = fields.Many2one(
        'car.engine', 
        string='Engine', 
        required=True
    )
    year = fields.Char(
        string='Year', 
        required=True
    )
    fuel_type = fields.Selection(
        selection=[
            ('petrol', 'Petrol'),
            ('diesel', 'Diesel'),
            ('electric', 'Electric'),
            ('hybrid', 'Hybrid')
        ],
        string='Fuel Type',
    )
    _sql_constraints = [
        ('unique_compatibility', 
         'unique(product_template_id, brand_id, model_id, engine_id)', 
         'This compatibility already exists!'),
    ]
    @api.onchange('brand_id')
    def _onchange_brand_id(self):
        if self.brand_id:
            return {'domain': {'model_id': [('brand_id', '=', self.brand_id.id)]}}
        return {'domain': {'model_id': []}}