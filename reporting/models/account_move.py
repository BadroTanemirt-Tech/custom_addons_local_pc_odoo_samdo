from odoo import models, fields, api

class AccountMove(models.Model):
    _inherit = 'account.move'

    opportunity_id = fields.Many2one('crm.lead', string='Opportunity')
    advance_payment = fields.Monetary(string='Advance Payment', compute='_compute_advance_payment', store=True, readonly=False)
    receipt_ref = fields.Char(string='Receipt Reference', compute='_compute_advance_payment', store=True)

    @api.depends('opportunity_id')
    def _compute_advance_payment(self):
        for move in self:
            if move.opportunity_id:
                receipt = self.env['payment.receipt'].search([('opportunity_id', '=', move.opportunity_id.id), ('state', '=', 'posted')], limit=1)
                if receipt:
                    move.advance_payment = receipt.amount
                    move.receipt_ref = f"{receipt.name} ({receipt.date})"
                else:
                    move.advance_payment = 0.0
                    move.receipt_ref = ""
            else:
                move.advance_payment = 0.0
                move.receipt_ref = ""

    @api.depends('line_ids.price_subtotal', 'line_ids.tax_base_amount', 'line_ids.tax_line_id', 'line_ids.price_total', 'currency_id', 'advance_payment')
    def _compute_amount(self):
        super()._compute_amount()
        for move in self:
            # We assume custom_contact_type or other modules might have modified amount_total
            move.amount_total = move.amount_total - move.advance_payment
