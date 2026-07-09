from odoo import models, fields

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    car_brand_id = fields.Many2one(
        'car.brand',
        string='Car Brand',
        related='order_id.selected_customer_car_id.brand_id',
        store=True,
        readonly=True
    )
    car_model_id = fields.Many2one(
        'car.model',
        string='Car Model',
        related='order_id.selected_customer_car_id.model_id',
        store=True,
        readonly=True
    )