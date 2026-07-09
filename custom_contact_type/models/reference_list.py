from odoo import models, fields

class ReferenceList(models.Model):
    _name = 'reference.list'
    _description = 'Reference List'
    _order = 'name'

    name = fields.Char(string='Reference', required=True)
    create_date = fields.Datetime(string='Creation Date', readonly=True)
    write_date = fields.Datetime(string='Last Edit Date', readonly=True)
