from odoo import models, fields

class CarEngine(models.Model):
    _name = 'car.engine'
    _description = 'Car Engine'
    _rec_name = 'name'
    _order = 'name'
    name = fields.Char(string='Engine Name')
    displacement = fields.Float(string='Displacement (L)')
    horsepower = fields.Integer(string='Horsepower')
    fuel_type = fields.Selection([
        ('petrol', 'Petrol'),
        ('diesel', 'Diesel'),
        ('electric', 'Electric'),
        ('hybrid', 'Hybrid')
    ], string='Fuel Type')
    description = fields.Text(string='Description')
    active = fields.Boolean(default=True)