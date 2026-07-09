#roumaissa: ajouter brand au filtrage dans sales reporting

from odoo import models, fields
class SaleReport(models.Model):
    _inherit = 'sale.report'

    brand_id = fields.Many2one(
        'product.brand',
        string='Brand',
        readonly=True
    )

    def _select_sale(self):
        return super()._select_sale() + """,
            pt.brand_id AS brand_id
        """

    def _from_sale(self):
        return super()._from_sale() + """
            LEFT JOIN product_product pp ON pp.id = l.product_id
            LEFT JOIN product_template pt ON pt.id = pp.product_tmpl_id
        """

    def _group_by_sale(self):
        return super()._group_by_sale() + """,
            pt.brand_id
        """
