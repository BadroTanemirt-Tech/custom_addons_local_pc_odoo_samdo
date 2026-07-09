from odoo import fields, models

class ProductTemplate(models.Model):
    """Adding field to product template"""
    _inherit = 'product.template'

    brand_ids = fields.Many2many(
        comodel_name='product.brand',
        relation='product_template_brand_rel',
        column1='product_tmpl_id',
        column2='brand_id',
        string='Brands',
        help="Brands of the Product")