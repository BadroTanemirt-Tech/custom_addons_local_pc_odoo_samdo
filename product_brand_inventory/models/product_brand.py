from odoo import api, fields, models

class ProductBrand(models.Model):
    _name = 'product.brand'
    _description = "Product brand details"

    name = fields.Char(string="Name", help="Name of the brand")
    brand_image = fields.Binary(string="Brand Image",
                                help="Brand image of product")
    member_ids = fields.One2many('product.template',
                                 'brand_ids',
                                 string="Products",
                                 help="Number of Products")
    product_count = fields.Char(string='Product Count',
                                help="Number of products",
                                compute='_compute_product_count', store=True)

    @api.depends('member_ids')
    def _compute_product_count(self):
        """Compute number of product added in product brand"""
        self.product_count = len(self.member_ids)
