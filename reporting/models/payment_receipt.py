from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import datetime


class PaymentReceiptLine(models.Model):
    _name = 'payment.receipt.line'
    _description = 'Payment Receipt Line'

    receipt_id = fields.Many2one(
        'payment.receipt', 
        string='Receipt', 
        ondelete='cascade'
    )
    currency_id = fields.Many2one(
        related='receipt_id.currency_id',
        string='Currency',
        readonly=True
    )
    description = fields.Char(string='Description')
    part_no = fields.Char(string='Part Number')
    quantity = fields.Float(string='Quantity', default=1.0)
    unit_price = fields.Monetary(string='Unit Price', currency_field='currency_id')
    cost = fields.Monetary(string='Cost', currency_field='currency_id')
    discount = fields.Float(string='Discount (%)', default=0.0)
    status = fields.Selection([
        ('delivered', 'Delivered'),
        ('not_delivered', 'Not Delivered')
    ], string='Delivery Status', required=True, default='not_delivered')
    amount = fields.Monetary(string='Amount', compute='_compute_amount', store=True, currency_field='currency_id')

    @api.depends('quantity', 'unit_price', 'discount')
    def _compute_amount(self):
        for line in self:
            if line.discount > 0:
                price_after_discount = line.unit_price * (1 - (line.discount / 100.0))
            else:
                price_after_discount = line.unit_price
            line.amount = line.quantity * price_after_discount


class PaymentReceipt(models.Model):
    _name = 'payment.receipt'
    _description = 'Payment Receipt'
    _order = 'id desc'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # ======================
    # CORE FIELDS
    # ======================
    name = fields.Char(
        string='Receipt No',
        required=True,
        copy=False,
        readonly=True,
        default='New',
        tracking=True
    )

    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        required=True,
        tracking=True
    )

    opportunity_id = fields.Many2one(
        'crm.lead',
        string='Opportunity',
        tracking=True
    )

    date = fields.Date(
        string='Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True
    )

    amount = fields.Float(
        string='Amount',
        required=True,
        tracking=True
    )

    currency_id = fields.Many2one(
        'res.currency',
        default=lambda self: self.env.company.currency_id.id
    )

    # ======================
    # PAYMENT INFO
    # ======================
    payment_methods= fields.Selection(
        [
            ('bank_transfer', 'Bank Transfer'),
            ('card', 'Card'),
            ('cash', 'Cash'),
            ('link_payment', 'Link Payment'),
            ('mix', 'Mixed'),
            ('cash_on_delivery', 'Cash on Delivery')
        ],
        string='Payment Method',
        required=True,
        default='cash'
    )

    payment_reference = fields.Char(
        string='Transaction ID'
    )

    ref = fields.Char(
        string='Reference'
    )

    show_header_banner = fields.Boolean(
        string='Show Header with Banner',
        default=True
    )

    invoice_ids = fields.One2many(
        'crm.temporary.invoice',
        'receipt_id',
        string='Invoices'
    )


    line_ids = fields.One2many(
        'payment.receipt.line',
        'receipt_id',
        string='Receipt Lines'
    )


    # ======================
    # RELATED (AUTO-FETCH)
    # ======================
    partner_email = fields.Char(
        related='partner_id.email',
        store=True
    )

    partner_phone = fields.Char(
        related='partner_id.phone',
        store=True
    )

    partner_phone_country_id = fields.Many2one(
        'res.country',
        related='partner_id.phone_country_id',
        string='Phone Country',
        store=True
    )

    partner_mobile = fields.Char(
        related='partner_id.mobile',
        store=True
    )

    partner_mobile_country_id = fields.Many2one(
        'res.country',
        related='partner_id.mobile_country_id',
        string='Mobile Country',
        store=True
    )

    partner_address = fields.Char(
        related='partner_id.contact_address',
        store=True
    )

    attachment_id = fields.Many2one('ir.attachment', string='Generated PDF')

    total_amount = fields.Monetary(
        string='Total Amount',
        compute='_compute_amounts',
        currency_field='currency_id',
        store=True
    )
    remaining_amount = fields.Monetary(
        string='Remaining Amount',
        compute='_compute_amounts',
        currency_field='currency_id',
        store=True
    )

    @api.depends('opportunity_id', 'amount', 'state', 'line_ids.amount')
    def _compute_amounts(self):
        VAT_RATE = 0.05
        for receipt in self:
            total = 0.0
            if receipt.line_ids:
                # Use receipt's own lines if they exist (snapshot approach)
                subtotal = sum(line.amount for line in receipt.line_ids)
                
                # Apply header-level discount from opportunity if not 'line' type
                opp = receipt.opportunity_id.sudo() if receipt.opportunity_id else False
                if opp and opp.discount_type != 'line':
                    discount_amount = 0.0
                    if opp.discount_type == 'percentage':
                        discount_amount = subtotal * (opp.discount_percentage or 0.0) / 100.0
                    elif opp.discount_type == 'fixed':
                        discount_amount = min(opp.opportunity_discount_amount or 0.0, subtotal)
                    subtotal -= discount_amount

                vat_amount = subtotal * VAT_RATE
                total = subtotal + vat_amount
            elif receipt.opportunity_id:
                # Fallback to opportunity lines (for old records)
                opp = receipt.opportunity_id.sudo()
                
                is_line_discount = opp.discount_type == 'line'

                base_total = sum(
                    (line.price or 0.0) * (line.quantity or 0.0)
                    for line in opp.customer_need_line_ids
                )

                if is_line_discount:
                    discounted_total = sum(
                        (line.price_after_discount or 0.0)
                        for line in opp.customer_need_line_ids
                    )
                    after_discount_subtotal = max(0.0, discounted_total)
                else:
                    discount_amount = opp.opportunity_discount_amount or 0.0
                    discount_amount = max(0.0, min(discount_amount, base_total))
                    after_discount_subtotal = max(0.0, base_total - discount_amount)

                vat_amount = after_discount_subtotal * VAT_RATE
                total = after_discount_subtotal + vat_amount
            
            receipt.total_amount = total
            
            if receipt.opportunity_id:
                all_receipts = self.env['payment.receipt'].sudo().search([
                    ('opportunity_id', '=', receipt.opportunity_id.id),
                    ('state', '=', 'posted'),
                    ('id', '!=', receipt.id)
                ])
                paid = sum(all_receipts.mapped('amount'))
                if receipt.state == 'posted':
                    paid += receipt.amount
                
                receipt.remaining_amount = max(0.0, total - paid)
            else:
                receipt.remaining_amount = 0.0

    # ======================
    # STATE
    # ======================
    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),
    ], default='draft', tracking=True)


    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        if self.opportunity_id and self.opportunity_id.partner_id != self.partner_id:
            self.opportunity_id = False
    
    def action_report_payment_receipt(self):
        """Queue the payment receipt report generation or reuse existing attachment."""
        self.ensure_one()

        # 1. Try to reuse attachment from current record
        if self.attachment_id:
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{self.attachment_id.id}?download=true',
                'target': 'self',
            }
        # 2. Try to find a matching record and reuse its attachment
        matching_record = self._find_existing_matching_record()
        if matching_record and matching_record.attachment_id:
            self.write({'attachment_id': matching_record.attachment_id.id})
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{matching_record.attachment_id.id}?download=true',
                'target': 'self',
            }
        # 3. Check if a task is already pending or processing BEFORE queuing
        existing_task = self.env['report.generation.queue'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('report_name', '=', 'reporting.action_report_payment_receipt'),
            ('status', 'in', ['pending', 'processing'])
        ], limit=1)

        if not existing_task:
            file_name = f"Receipt_{self.name.replace('/', '_')}.pdf"
            self.env['report.generation.queue'].create({
                'res_model': self._name,
                'res_id': self.id,
                'report_name': 'reporting.action_report_payment_receipt',
                'file_name': file_name,
                'source': self.env.context.get('report_source', 'crm'),
            })

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Receipt Queued'),
                    'message': _('Your payment receipt is being generated in the background.'),
                    'type': 'info',
                    'sticky': False,
                }
            }
        
        else:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Already in Queue'),
                    'message': _('This receipt is already being generated. You will be notified when it is ready.'),
                    'type': 'warning',
                    'sticky': False,
                }
            }



    def _find_existing_matching_record(self):
        """Search for an existing receipt with the same data as current record."""
        self.ensure_one()
        
        # Search for all records for this partner, most recent first
        records = self.search([
            ('partner_id', '=', self.partner_id.id),
            ('attachment_id', '!=', False),
            ('id', '!=', self.id)
        ], order='id desc')

        for record in records:
            # Compare basic fields: Opportunity, Date, Amount, Payment Method, Reference
            if (record.opportunity_id == self.opportunity_id and
                record.date == self.date and
                abs(record.amount - self.amount) < 0.01 and
                record.payment_methods == self.payment_methods and
                (record.payment_reference or '') == (self.payment_reference or '') and
                (record.ref or '') == (self.ref or '') and
                abs(record.total_amount - self.total_amount) < 0.01 and
                abs(record.remaining_amount - self.remaining_amount) < 0.01):
                
                # Compare line count
                if len(record.line_ids) != len(self.line_ids):
                    continue
                
                # Compare each line content
                line_match = True
                for l1, l2 in zip(record.line_ids, self.line_ids):
                    if (l1.description != l2.description or
                        (l1.part_no or '') != (l2.part_no or '') or
                        abs(l1.quantity - l2.quantity) > 0.001 or
                        abs(l1.unit_price - l2.unit_price) > 0.01 or
                        abs(l1.discount - l2.discount) > 0.001 or
                        abs(l1.cost - l2.cost) > 0.01 or
                        l1.delivery != l2.delivery):
                        line_match = False
                        break
                if not line_match:
                    continue
                
                # Check Invoice column settings if any invoice is linked (affects receipt layout)
                inv1 = record.invoice_ids[0] if record.invoice_ids else False
                inv2 = self.invoice_ids[0] if self.invoice_ids else False
                if inv1 or inv2:
                    if not (inv1 and inv2):
                        continue
                    if (inv1.show_reference_column != inv2.show_reference_column or
                        inv1.show_car_details != inv2.show_car_details):
                        continue

                return record
        return False

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('payment.receipt') or 'New'
        
        records = super().create(vals_list)
        
        for rec in records:
            if rec.state == 'posted':
                rec._queue_report_generation()
        return records

    def write(self, vals):
        # When a receipt is edited, its previously generated PDF attachment becomes stale.
        # Clear the cached attachment so the next download regenerates the PDF.
        # Skip this if we are explicitly setting attachment_id (e.g. from background job or matching)
        if vals and 'attachment_id' not in vals:
            for record in self:
                if record.attachment_id:
                    # Using sudo() to ensure we can clear it regardless of permissions
                    record.sudo().attachment_id = False

        res = super().write(vals)
        if 'state' in vals and vals['state'] == 'posted':
            for rec in self:
                rec._queue_report_generation()
        return res

    def _queue_report_generation(self):
        """Internal helper to safely queue report generation without duplicates."""
        self.ensure_one()
        if self.attachment_id:
            return

        # Check if a task is already pending or processing for this record
        existing_task = self.env['report.generation.queue'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('report_name', '=', 'reporting.action_report_payment_receipt'),
            ('status', 'in', ['pending', 'processing'])
        ], limit=1)

        if existing_task:
            return

        # Attempt to reuse existing attachment if possible
        matching_record = self._find_existing_matching_record()
        if matching_record and matching_record.attachment_id:
            self.write({'attachment_id': matching_record.attachment_id.id})
            return


    @api.constrains('opportunity_id')
    def _check_opportunity_receipt(self):
        for rec in self:
            if rec.opportunity_id:
                duplicate = self.search([
                    ('opportunity_id', '=', rec.opportunity_id.id),
                    ('id', '!=', rec.id)
                ])
                if duplicate:
                    raise ValidationError("This opportunity already has a payment receipt.")

    # ======================
    # VALIDATION
    # ======================
    @api.constrains('amount')
    def _check_amount(self):
        for rec in self:
            if rec.amount <= 0:
                raise ValidationError("Amount must be greater than zero.")

    # ======================
    # ACTIONS
    # ======================
    def action_post(self):
        
        for rec in self:
            rec.state = 'posted'
 
    def action_set_draft(self):

        for rec in self:
            rec.state = 'draft'

    def get_payment_methods_display_label(self):
        """Return the display label for the payment_methods field."""
        self.ensure_one()
        payment_method_options = {
            'bank_transfer': 'Bank Transfer',
            'card': 'Card',
            'cash': 'Cash',
            'link_payment': 'Link Payment',
            'mix': 'Mixed',
            'cash_on_delivery': 'Cash on Delivery'
        }
        return payment_method_options.get(self.payment_methods, self.payment_methods or '')