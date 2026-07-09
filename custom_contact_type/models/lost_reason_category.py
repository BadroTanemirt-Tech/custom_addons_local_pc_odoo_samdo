from odoo import models, fields, api


class LostReasonCategory(models.Model):
    _name = 'crm.lost.reason.category'
    _description = 'Lost Reason Category'
    _order = 'sequence, id'

    name = fields.Char(string='Category Name', required=True, translate=True)
    description = fields.Text(string='Description', translate=True)
    sequence = fields.Integer(string='Sequence', default=10)
    active = fields.Boolean(string='Active', default=True)

    _sql_constraints = [
        ('name_unique', 'unique(name)', 'Category name must be unique!')
    ]
