from odoo import models, fields, api

class ProductTemplate(models.Model):
    _inherit = 'product.template'

    oem_number = fields.Char(string="OEM")
    gpn_number = fields.Char(string="GPN")
    internal_reference_V2 = fields.Char(string="Internal Reference_v2")
    epc = fields.Char(string="EPC Name")
    brand_id = fields.Many2one('product.brand', string='Brand of Spare')


    standard_price = fields.Float(
        'Cost', 
        compute='_compute_standard_price',
        inverse='_set_standard_price', 
        search='_search_standard_price',
        digits='Product Price', 
        groups="base.group_user",
        store=True,
        help="Value of the product...")     

    total_cost = fields.Monetary(
        string='Total Cost',
        compute='_compute_total_cost',
        currency_field='cost_currency_id',
        groups="base.group_user",
        store=True
    )
    total_price = fields.Monetary(
        string='Total Price',
        compute='_compute_total_price',
        currency_field='currency_id',
        groups="base.group_user",
        store=True
    )

    @api.depends('standard_price', 'qty_available')
    def _compute_total_cost(self):
        for product in self:
            product.total_cost = product.standard_price * product.qty_available

    @api.depends('list_price', 'qty_available')
    def _compute_total_price(self):
        for product in self:
            product.total_price = product.list_price * product.qty_available

    def action_view_compatibility(self):
        self.ensure_one()
        return {
            'name': 'Cars Compatibility',
            'type': 'ir.actions.act_window',
            'res_model': 'product.compatibility',
            'view_mode': 'list,form',
            'target': 'new',
            'domain': [('product_template_id', '=', self.id)],
        }   

