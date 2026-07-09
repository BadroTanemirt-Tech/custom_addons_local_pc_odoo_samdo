from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class PaymentReceiptWizard(models.TransientModel):
    _name = 'payment.receipt.wizard'
    _description = 'Payment Receipt Wizard'

    opportunity_id = fields.Many2one('crm.lead', string='Opportunity', required=True)
    partner_id = fields.Many2one('res.partner', string='Customer', related='opportunity_id.partner_id', readonly=True)
    
    currency_id = fields.Many2one('res.currency', string='Currency', default=lambda self: self.env.company.currency_id)
    
    amount = fields.Float(string='Received Amount', required=True)
    
    total_amount = fields.Float(string='Total Amount', compute='_compute_amounts')
    remaining_amount = fields.Float(string='Remaining Amount', compute='_compute_amounts')
    show_header_banner = fields.Boolean(string='Show Header with Banner', default=True)

    @api.depends('opportunity_id', 'amount')
    def _compute_amounts(self):
        for wizard in self:
            total = 0.0
            if wizard.opportunity_id:
                opp = wizard.opportunity_id.sudo()
                is_line_discount = opp.discount_type == 'line'
                base_total = sum((line.price or 0.0) * (line.quantity or 0.0) for line in opp.customer_need_line_ids)

                if is_line_discount:
                    discounted_total = sum((line.price_after_discount or 0.0) for line in opp.customer_need_line_ids)
                    after_discount_subtotal = max(0.0, discounted_total)
                else:
                    discount_amount = opp.opportunity_discount_amount or 0.0
                    discount_amount = max(0.0, min(discount_amount, base_total))
                    after_discount_subtotal = max(0.0, base_total - discount_amount)

                vat_amount = after_discount_subtotal * 0.05
                total = after_discount_subtotal + vat_amount
            
            wizard.total_amount = total
            
            if wizard.opportunity_id:
                all_receipts = self.env['payment.receipt'].sudo().search([
                    ('opportunity_id', '=', wizard.opportunity_id.id),
                    ('state', '=', 'posted')
                ])
                paid = sum(all_receipts.mapped('amount'))
                paid += wizard.amount
                wizard.remaining_amount = max(0.0, total - paid)
            else:
                wizard.remaining_amount = 0.0

    date = fields.Date(string='Date', default=fields.Date.context_today, required=True)
    payment_methods = fields.Selection(
        [
            ('bank_transfer', 'Bank Transfer'),
            ('card', 'Card'),
            ('cash', 'Cash'),
            ('link_payment', 'Link Payment'),
            ('mix', 'Mixed'),
            ('cash_on_delivery', 'Cash on Delivery')
        ],
        string='Payment Method',
        default='cash'
    )
    payment_reference = fields.Char(string='Transaction ID')
    ref = fields.Char(string='Reference')

    product_name_display = fields.Selection(
        [('epc', 'EPC'), ('spare_name', 'Spare Parts Name')],
        string='Product Name Display',
        default='spare_name',
        required=True
    )


    selected_line_ids = fields.Many2many(
        'customer.need.line',
        string='Selected Lines',
        help="Select the lines to include in this receipt."
    )

    @api.model
    def default_get(self, fields_list):
        res = super(PaymentReceiptWizard, self).default_get(fields_list)
        active_id = self.env.context.get('active_id')
        if active_id:
            lead = self.env['crm.lead'].browse(active_id)
            res['opportunity_id'] = lead.id
            res['selected_line_ids'] = [(6, 0, lead.customer_need_line_ids.ids)]
        return res

    def action_create_receipt(self):
        self.ensure_one()
        _logger.info("action_create_receipt called for wizard %s", self.id)
        if self.amount <= 0:
            raise ValidationError(_("Amount must be greater than zero."))

        # Try to find a matching receipt first
        
        matching_receipt = self._find_matching_receipt()
        receipt_obj = self.env['payment.receipt']
        
        if matching_receipt:
            _logger.info("Updating existing matching receipt %s", matching_receipt.id)
            if matching_receipt.attachment_id:
                matching_receipt.attachment_id = False
            
            res = matching_receipt.action_report_payment_receipt()
            if isinstance(res, dict) and 'params' in res:
                res['params']['next'] = {'type': 'ir.actions.act_window_close'}
            return res

        # Check for existing receipt
        existing = receipt_obj.search_count([('opportunity_id', '=', self.opportunity_id.id)])
        if existing > 0:
            raise ValidationError(_("A payment receipt already exists for this opportunity."))

        def get_line_desc(line):
            s_name = (line.spare_name_id.name if line.spare_name_id else '') or (line.spare_name or '')
            epc_val = line.epc or ''
            ref = line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else '')
            if self.product_name_display == 'epc':
                return epc_val or s_name or ref or '-'
            return s_name or epc_val or ref or '-'

        # Create new receipt with lines copied from wizard
        receipt_vals = {
            'opportunity_id': self.opportunity_id.id,
            'show_header_banner': self.show_header_banner,
            'partner_id': self.opportunity_id.partner_id.id,
            'partner_phone': self.opportunity_id.partner_id.phone,
            'partner_mobile': self.opportunity_id.partner_id.mobile,
            'amount': self.amount,
            'date': self.date,
            'payment_methods': self.payment_methods,
            'payment_reference': self.payment_reference,
            'ref': self.ref,
            'state': 'posted',
            'line_ids': [(0, 0, {
                'description': get_line_desc(line),
                'part_no': line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else ''),
                'quantity': line.quantity,
                'unit_price': line.price,
                'cost': line.cost,
                'discount': line.discount,
                'status': line.status,
            }) for line in self.selected_line_ids],
        }

        
        receipt = receipt_obj.create(receipt_vals)
        _logger.info("Created new receipt %s", receipt.id)

        res = receipt.action_report_payment_receipt()
        if isinstance(res, dict) and 'params' in res:
            res['params']['next'] = {'type': 'ir.actions.act_window_close'}
        return res

    def _find_matching_receipt(self):
        """Find a receipt matching the wizard's data."""
        self.ensure_one()
        records = self.env['payment.receipt'].search([
            ('opportunity_id', '=', self.opportunity_id.id),
        ], order='id desc')

        for record in records:
            if (record.date == self.date and
                abs(record.amount - self.amount) < 0.01 and
                record.payment_methods == self.payment_methods and
                (record.payment_reference or '') == (self.payment_reference or '') and
                (record.ref or '') == (self.ref or '')):
                
                # Compare line count
                if len(record.line_ids) != len(self.selected_line_ids):
                    continue
                
                # Compare each line content
                match = True
                for rec_line, wizard_line in zip(record.line_ids, self.selected_line_ids):
                    # Description logic
                    s_name = (wizard_line.spare_name_id.name if wizard_line.spare_name_id else '') or (wizard_line.spare_name or '')
                    epc_val = wizard_line.epc or ''
                    ref_val = wizard_line._get_reference_string() if hasattr(wizard_line, '_get_reference_string') else (wizard_line.reference.display_name if wizard_line.reference else '')
                    if self.product_name_display == 'epc':
                        wizard_desc = epc_val or s_name or ref_val or '-'
                    else:
                        wizard_desc = s_name or epc_val or ref_val or '-'
                    
                    if (rec_line.description != wizard_desc or
                        (rec_line.part_no or '') != ((wizard_line._get_reference_string() if hasattr(wizard_line, '_get_reference_string') else (wizard_line.reference.display_name if wizard_line.reference else '')) or '') or
                        abs(rec_line.quantity - wizard_line.quantity) > 0.001 or
                        abs(rec_line.unit_price - wizard_line.price) > 0.01 or
                        abs(rec_line.discount - wizard_line.discount) > 0.001 or
                        abs(rec_line.cost - wizard_line.cost) > 0.01 or
                        rec_line.status != self.status):
                        match = False
                        break
                
                if match:
                    return record
        return False
