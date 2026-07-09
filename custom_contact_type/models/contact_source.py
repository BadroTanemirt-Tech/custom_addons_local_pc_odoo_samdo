from odoo import models, fields

class ContactSource(models.Model):
    _name = 'contact.source'
    _description = 'Contact Source'
    _order = 'name'

    name = fields.Char(string='Source', required=True, translate=True)
    active = fields.Boolean(default=True)