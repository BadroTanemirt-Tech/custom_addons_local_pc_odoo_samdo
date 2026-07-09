# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError

class CrmInvoiceResendWizard(models.TransientModel):
    _name = 'crm.invoice.resend.wizard'
    _description = 'Invoice Resend Options Wizard'

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True, readonly=True)

    def action_new_invoice(self):
        """ New Download: Open the original Wizard to create a new invoice """
        self.ensure_one()
        return {
            'name': _('Download Invoice'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.invoice.download.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'active_id': self.lead_id.id}
        }

    def action_redownload_last(self):
        """ Redownload: Download the last generated invoice """
        self.ensure_one()
        if not self.lead_id.last_invoice_attachment_id:
            raise UserError(_("No previous invoice found to download."))
        
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{self.lead_id.last_invoice_attachment_id.id}?download=true',
            'target': 'self',
        }