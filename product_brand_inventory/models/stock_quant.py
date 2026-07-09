from odoo import fields, models

class StockQuant(models.Model):
    _inherit = 'stock.quant'

    brand_ids = fields.Many2many(related='product_id.brand_ids',
                                 string='Brands', readonly=True,
                                 # store=True has been removed as a best practice
                                 help="Brand of the product")