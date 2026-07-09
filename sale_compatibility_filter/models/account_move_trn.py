from odoo import models, fields
#roumaissa: trn dans invoice 
class AccountMove(models.Model):
    _inherit = 'account.move'

    partner_trn = fields.Char(
        string="Customer TRN",
        related='partner_id.trn',
        store=True,
        readonly=True
    )

    show_trn = fields.Boolean(
        string="Show TRN",
        default=False
    )
