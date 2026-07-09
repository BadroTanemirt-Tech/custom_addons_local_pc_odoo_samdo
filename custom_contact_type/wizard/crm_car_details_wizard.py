from odoo import models, fields

class CrmCarDetailsWizard(models.TransientModel):
    _name = 'crm.car.details.wizard'
    _description = 'Car Details Popup'

    car_id = fields.Many2one('customer.car', string='Car', readonly=True)

    brand_id = fields.Many2one(related='car_id.brand_id', string='Brand', readonly=True)
    model_id = fields.Many2one(related='car_id.model_id', string='Model', readonly=True)
    engine_id = fields.Many2one(related='car_id.engine_id', string='Engine', readonly=True)
    year = fields.Char(related='car_id.year', string='Year', readonly=True)
    vin = fields.Char(related='car_id.vin', string='VIN/CHASSIS', readonly=True)
    car_photo = fields.Image(related='car_id.car_photo', string="Car Photo", readonly=True)
    vin_photo = fields.Image(related='car_id.vin_photo', string="VIN Photo", readonly=True)
    notes = fields.Text(string='Notes')