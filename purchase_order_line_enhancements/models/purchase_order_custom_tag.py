from odoo import models, fields

class PurchaseOrderCustomTag(models.Model):
    _name = 'purchase.order.custom.tag'
    _description = 'Purchase Order Custom Tag'
    name = fields.Char(string='Tag Name', required=True, copy=False)
    color = fields.Integer(string='Color Index')
    _sql_constraints = [
        ('name_uniq', 'unique (name)', "Tag name must be unique!"),
    ]