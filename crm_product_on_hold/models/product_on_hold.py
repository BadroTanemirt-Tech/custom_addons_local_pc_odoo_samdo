from odoo import models, fields


class ProductOnHold(models.Model):
    _name = 'product.on.hold'
    _description = 'Product On Hold'
    _order = 'id desc'

    reference = fields.Char(string='Reference', index=True)
    epc_name = fields.Char(string='EPC Name')
    product_name = fields.Char(string='Product Name')
    product_type = fields.Selection(
        [
            ('goods', 'Goods'),
            ('service', 'Service'),
            ('consu', 'Consumable'),
        ],
        string='Product Type',
        default='goods',
    )
    cost = fields.Monetary(string='Cost', currency_field='company_currency_id')
    price = fields.Monetary(string='Price', currency_field='company_currency_id')
    status = fields.Selection(
        [
            ('on_hold', 'On Hold'),
            ('done', 'Done'),
        ],
        string='Status',
        default='on_hold',
    )
    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True, ondelete='cascade')
    product_tmpl_id = fields.Many2one('product.template', string='Created Product', readonly=True)
    company_currency_id = fields.Many2one('res.currency', string='Company Currency', related='lead_id.company_currency', store=False)
