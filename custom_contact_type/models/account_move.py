from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'
    
    # Changed from Many2one to Many2many to allow multiple cars
    selected_customer_car_id = fields.Many2many(
        'customer.car',
        string='Customer Vehicles',
        domain="[('partner_id', '=', partner_id)]",
        readonly=True
    )
    
    # Customer address field for invoice
    customer_address = fields.Text(
        string="Customer Address",
        help="Address from the sale order, can be edited manually."
    )
    
    # Note: Related fields removed as they don't work with Many2many
    # Use selected_customer_car_id directly in templates instead