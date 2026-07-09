from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError

class CRMLead(models.Model):
    _inherit = 'crm.lead'

    payment_receipt_id = fields.Many2one('payment.receipt', string='Payment Receipt', copy=False)
    payment_receipt_count = fields.Integer(compute='_compute_payment_receipt_count')
    show_receipt_button = fields.Boolean(compute='_compute_show_buttons')

    def _compute_payment_receipt_count(self):
        for lead in self:
            lead.payment_receipt_count = self.env['payment.receipt'].search_count([('opportunity_id', '=', lead.id)])

    def action_create_payment_receipt(self):
        self.ensure_one()
        if self.payment_receipt_count > 0:
            raise ValidationError(_("A payment receipt already exists for this opportunity."))
        
        return {
            'name': _('Create Payment Receipt'),
            'type': 'ir.actions.act_window',
            'res_model': 'payment.receipt.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_opportunity_id': self.id,
            },
        }

    def action_view_payment_receipt(self):
        self.ensure_one()
        receipt = self.env['payment.receipt'].search([('opportunity_id', '=', self.id)], limit=1)
        if not receipt:
            return self.action_create_payment_receipt()
        
        return {
            'name': _('Payment Receipt'),
            'type': 'ir.actions.act_window',
            'res_model': 'payment.receipt',
            'res_id': receipt.id,
            'view_mode': 'form',
            'target': 'current',
        }

    proposal_ids = fields.One2many(
        'invoice.management',
        'lead_id',
        string='Proposals',
        copy=False,
    )
    
    proposal_count_smart = fields.Integer(
        string="Proposals Count", 
        compute='_compute_proposal_count_smart'
    )

    def _compute_proposal_count_smart(self):
        for lead in self:
            lead.proposal_count_smart = len(lead.proposal_ids)

    def action_view_smart_proposals(self):
        self.ensure_one()
        domain = [('lead_id', '=', self.id)]
        list_view = self.env.ref('reporting.view_invoice_management_list')
        form_view = self.env.ref('reporting.view_invoice_management_form')
        return {
            'name': _('Proposals'),
            'type': 'ir.actions.act_window',
            'res_model': 'invoice.management',
            'view_mode': 'list,form',
            'view_id': list_view.id,
            'views': [(list_view.id, 'list'), (form_view.id, 'form')],
            'domain': domain,
            'context': {
                'default_lead_id': self.id,
                'default_customer_name': self.partner_id.name or self.partner_name
            },
        }

    temporary_invoice_ids = fields.One2many(
        'crm.temporary.invoice',
        'opportunity_id',
        string='Temporary Invoices',
        copy=False,
    )
    temporary_invoice_count = fields.Integer(
        string='InvoicesCount',
        compute='_compute_temporary_invoice_count',
        store=False,
    )

    def _compute_temporary_invoice_count(self):
        for lead in self:
            lead.temporary_invoice_count = len(lead.temporary_invoice_ids)

    def action_view_temporary_invoices(self):
        """Open list of temporary invoices for this opportunity."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Invoices'),
            'res_model': 'crm.temporary.invoice',
            'view_mode': 'list,form',
            'domain': [('opportunity_id', '=', self.id)],
            'context': {'default_opportunity_id': self.id, 'default_salesperson_id': self.env.user.id},
        }

    invoice_generated = fields.Boolean(string="Invoice Generated", default=False, copy=False)
    last_invoice_attachment_id = fields.Many2one('ir.attachment', string="Last Invoice Attachment", copy=False)
    base_invoice_number = fields.Char(string="Base Invoice Number", copy=False) 

    show_download_invoice_button = fields.Boolean(
        string='Show Download Invoice',
        compute='_compute_show_download_invoice_button',
        store=False,
    )

    @api.depends('stage_id')
    def _compute_show_download_invoice_button(self):
        """Show Download Invoice button only when stage is Won."""
        won_names = ('Won', 'WON')
        for lead in self:
            stage_name = lead.stage_id.name if lead.stage_id else ''
            lead.show_download_invoice_button = stage_name in won_names

    def action_open_invoice_wizard(self):
        """Open wizard to select payment type and generate/download temporary invoice PDF."""
        self.ensure_one()
        if not self.customer_need_line_ids:
            raise UserError(_('Add at least one customer need line before generating an invoice.'))
        return {
            'name': _('Download Invoice'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.invoice.download.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_opportunity_id': self.id,
                'active_id': self.id,
                'active_model': 'crm.lead',
                'report_source': 'crm',
            },
        }

    show_proposal_button = fields.Boolean(string='Show Proposal Button', compute='_compute_show_buttons', store=False)
    show_resend_button = fields.Boolean(string='Show Resend Button', compute='_compute_show_buttons', store=False)

    @api.depends('stage_id', 'proposal_sent', 'call_1_done', 'call_2_done', 'call_3_done')
    def _compute_show_buttons(self):
        """Compute button visibility using the current stage and proposal state."""
        for lead in self:
            stage_name = (lead.stage_id.name or '').strip()
            stage_is_proposal = stage_name.lower() == 'proposal sent'
            stage_is_waiting = stage_name.lower() == 'waiting for response'

            lead.show_proposal_button = stage_is_proposal and not lead.proposal_sent
            lead.show_receipt_button = stage_is_proposal
            lead.show_resend_button = stage_is_waiting and bool(lead.proposal_sent)
            lead.show_stage_buttons = stage_is_waiting
            lead.show_call_1_button = stage_is_waiting and not lead.call_1_done
            lead.show_recall_1_button = stage_is_waiting and lead.call_1_done
            lead.show_call_2_button = stage_is_waiting and not lead.call_2_done
            lead.show_recall_2_button = stage_is_waiting and lead.call_2_done
            lead.show_call_3_button = stage_is_waiting and not lead.call_3_done
            lead.show_recall_3_button = stage_is_waiting and lead.call_3_done

    def action_send_proposal(self):
        self.ensure_one()
        action = super(CRMLead, self).action_send_proposal()
        if action.get('res_model') == 'crm.proposal.wizard':
            ctx = dict(action.get('context') or {})
            ctx.update({
                'default_lead_id': self.id,
                'active_id': self.id,
                'active_model': 'crm.lead',
                'report_source': 'crm',
            })
            action['context'] = ctx
        return action

    def action_open_resend_wizard(self):
        self.ensure_one()
        return {
            'name': _('Resend Proposal Options'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.resend.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_lead_id': self.id,
                'active_id': self.id,
                'active_model': 'crm.lead',
            },
        }

    invoice_count_smart = fields.Integer(string="Invoices Count", compute='_compute_invoice_count_smart')

    def _compute_invoice_count_smart(self):
        for lead in self:
            domain = [('move_type', '=', 'out_invoice')]
            if 'sale_order_ids' in self._fields and lead.sale_order_ids:
                domain.append(('invoice_origin', 'in', lead.sale_order_ids.mapped('name')))
            else:
                domain.append(('invoice_origin', '=', lead.name))
            
            lead.invoice_count_smart = self.env['account.move'].search_count(domain)

    def action_view_smart_invoices(self):
        self.ensure_one()
        domain = [('move_type', '=', 'out_invoice')]
        
        if 'sale_order_ids' in self._fields and self.sale_order_ids:
            domain.append(('invoice_origin', 'in', self.sale_order_ids.mapped('name')))
        else:
            domain.append(('invoice_origin', '=', self.name))
            
        return {
            'name': _('Invoices'),
            'type': 'ir.actions.act_window',
            'res_model': 'account.move',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'default_move_type': 'out_invoice', 'default_partner_id': self.partner_id.id, 'default_opportunity_id': self.id},
        }
