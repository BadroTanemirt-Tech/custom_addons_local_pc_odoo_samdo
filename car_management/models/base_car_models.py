from odoo import models, fields, api

class BaseCarBrand(models.Model):
    _name = 'car.brand'
    _description = 'Car Brand (Base)'
    
    name = fields.Char(required=True)
    active = fields.Boolean(default=True)

class BaseCarModel(models.Model):
    _name = 'car.model'
    _description = 'Car Model (Base)'
    
    name = fields.Char(required=True)
    brand_id = fields.Many2one('car.brand', required=True)
    active = fields.Boolean(default=True)

class BaseCarEngine(models.Model):
    _name = 'car.engine'
    _description = 'Car Engine (Base)'
    
    name = fields.Char(required=True)
    fuel_type = fields.Selection([
        ('petrol', 'Petrol'),
        ('diesel', 'Diesel'),
        ('electric', 'Electric'),
        ('hybrid', 'Hybrid')
    ])
    active = fields.Boolean(default=True)