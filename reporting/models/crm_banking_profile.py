from odoo import models, fields

class CrmBankingProfile(models.Model):
    _name = 'crm.banking.profile'
    _description = 'CRM Banking Profile'

    name = fields.Char(string='Profile Name', required=True)
    bank_name = fields.Char(string='Bank Name', required=True)
    account_holder_name = fields.Char(string='Account Holder Name', required=True)
    account_name = fields.Char(string='Account Name')
    account_currency_id = fields.Many2one('res.currency', string='Account Currency')
    iban = fields.Char(string='IBAN')
    bic_swift = fields.Char(string='BIC/SWIFT')
    account_number = fields.Char(string='Account Number')
    routing_code = fields.Char(string='Routing Code')
