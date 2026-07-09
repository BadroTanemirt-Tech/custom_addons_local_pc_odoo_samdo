from odoo import models, fields, api
from odoo.exceptions import AccessError
class CarModel(models.Model):
    _name = 'car.model'
    _description = 'Car Model'
    _rec_name = 'name'
    _order = 'brand_id, name'
    name = fields.Char(string='Model Name', required=True)
    brand_id = fields.Many2one('car.brand', string='Brand', required=True, ondelete='restrict')
    year = fields.Char(string='Year')
    description = fields.Text(string='Description')
    active = fields.Boolean(default=True)


    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group('car_management.group_car_management_manager'):
            raise AccessError("Only users with the 'Car Management Manager' role can create car models.")
        return super(CarModel, self).create(vals_list)