from odoo import models, fields, api

class TecDocProductCache(models.Model):
    _name = 'tecdoc.product.cache'
    _description = 'TecDoc Search Result Storage'
    _rec_name = 'product_name'
    _order = 'create_date desc'

    tecdoc_article_id = fields.Char(string="TecDoc Article ID", required=True, index=True)
    
    brand_car = fields.Char(string="Car Brand")
    model_name_ref = fields.Char(string="Car Model")
    compatibility = fields.Char(string="Car Compatibility")
    
    product_category = fields.Char(string="Product Category")
    
    brand_name = fields.Char(string="Brand Product", index=True) 
    product_name = fields.Char(string="Spare Name", required=True)
    part_number = fields.Char(string="Part Number (OEM)", index=True)
    part_number_clean = fields.Char(string="Clean Part Number", index=True)
    
    image_url = fields.Char(string="Image URL")
    specs_json = fields.Text(string="Technical Specs (JSON)")
    
    odoo_product_id = fields.Many2one('product.product', string="Linked Odoo Product", ondelete='set null')

    _sql_constraints = [
        ('tecdoc_article_uniq', 'unique (tecdoc_article_id)', 'This TecDoc Item is already cached!')
    ]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'part_number' in vals and vals['part_number']:
                vals['part_number_clean'] = "".join(c.upper() for c in vals['part_number'] if c.isalnum())
        return super().create(vals_list)