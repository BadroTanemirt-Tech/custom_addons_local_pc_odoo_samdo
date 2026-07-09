from odoo import models, fields

class Country(models.Model):
    _inherit = 'res.country'
    _order = 'is_priority desc, priority_sequence asc, name asc'

    is_priority = fields.Boolean(string="Priority Country", index=True)
    priority_sequence = fields.Integer(string="Priority Sequence", default=99, index=True)