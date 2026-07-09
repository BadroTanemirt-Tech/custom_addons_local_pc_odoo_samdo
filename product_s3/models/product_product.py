from odoo import models, fields

class ProductProduct(models.Model):
    _inherit = 'product.product'

    image_s3_url = fields.Char("S3 Image URL", readonly=True)
