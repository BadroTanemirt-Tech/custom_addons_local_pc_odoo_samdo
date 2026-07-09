from odoo import models, fields, api
from odoo.exceptions import ValidationError

class SparePartMasterName(models.Model):
    _name = 'spare.part.master.name'
    _description = 'Approved Master Name for Spare Parts'
    _order = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    name = fields.Char(
        string='Approved Name',
        required=True,
        copy=False,
        index=True,
        tracking=True
    )
    _sql_constraints = [
        ('name_uniq', 'unique (name)', 'The master name must be unique!')
    ]
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' in vals:
                vals['name'] = vals['name'].strip()
        return super().create(vals_list)
    def write(self, vals):
        if 'name' in vals:
            vals['name'] = vals['name'].strip()
        return super().write(vals)