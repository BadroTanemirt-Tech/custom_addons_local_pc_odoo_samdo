from odoo import api, fields, models

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    type = fields.Selection(
        selection=[
            ('consu', 'Goods (Stockable)'),
            ('service', 'Service'),
            ('combo', 'Combo'),
        ],
        default='consu',
        string="Product Type"
    )
    
    is_stockable = fields.Boolean(
        string="Stockable",
        compute="_compute_is_stockable",
        store=True
    )
    
    @api.depends('type')
    def _compute_is_stockable(self):
        for product in self:
            product.is_stockable = (product.type == 'consu')