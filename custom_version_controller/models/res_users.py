from odoo import models, fields

class ResUsers(models.Model):
    _inherit = 'res.users'

    last_seen_version_id = fields.Many2one('custom.version.history', string='Last Seen Version')
