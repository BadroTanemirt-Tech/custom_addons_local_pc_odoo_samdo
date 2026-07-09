from odoo import models, fields

class ResUsers(models.Model):
    _inherit = 'res.users'

    signature_stamp = fields.Image(string="Signature & Stamp")
    title = fields.Many2one(
        'res.partner.title',
        related='partner_id.title',
        string='Title',
        readonly=False,
        store=True,
    )