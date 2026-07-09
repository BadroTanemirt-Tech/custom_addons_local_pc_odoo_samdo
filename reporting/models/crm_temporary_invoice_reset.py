# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError

class CrmTemporaryInvoiceResetRequest(models.Model):
    _name = 'crm.temporary.invoice.reset.request'
    _description = 'CRM Temporary Invoice Reset Request'
    _order = 'request_date desc'

    def _auto_init(self):
        # Handle field type change from Selection (varchar) to Many2one (int)
        self.env.cr.execute("""
            SELECT data_type 
            FROM information_schema.columns 
            WHERE table_name = 'crm_temporary_invoice_reset_request' AND column_name = 'snapshot_courier_partner'
        """)
        res = self.env.cr.fetchone()
        if res and res[0] == 'character varying':
            # Rename the old column to avoid conversion error
            self.env.cr.execute("ALTER TABLE crm_temporary_invoice_reset_request RENAME COLUMN snapshot_courier_partner TO snapshot_courier_partner_legacy")
        return super()._auto_init()

    invoice_id = fields.Many2one('crm.temporary.invoice', string='Invoice', required=True, ondelete='cascade')
    reason = fields.Text(string='Reason', required=True)
    request_user_id = fields.Many2one('res.users', string='Requesting User', default=lambda self: self.env.user)
    request_date = fields.Datetime(string='Request Date', default=fields.Datetime.now)
    admin_user_id = fields.Many2one('res.users', string='Approving Admin')
    acceptance_date = fields.Datetime(string='Acceptance Date')
    state = fields.Selection([
        ('requested', 'Requested'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected')
    ], string='Status', default='requested')

    # Snapshot Fields - Header
    snapshot_name = fields.Char(string='Invoice Number')
    snapshot_invoice_date = fields.Date(string='Invoice Date')
    snapshot_salesperson_name = fields.Char(string='Salesperson')
    snapshot_customer_name = fields.Char(string='Customer Name')
    snapshot_trn = fields.Char(string='TRN')
    snapshot_phone = fields.Char(string='Phone')
    snapshot_address = fields.Char(string='Address')
    snapshot_street = fields.Char(string='Street')
    snapshot_city = fields.Char(string='City')
    snapshot_state_id = fields.Many2one('res.country.state', string='Snapshot State')
    snapshot_country_id = fields.Many2one('res.country', string='Snapshot Country')
    snapshot_override_car_id = fields.Many2one('customer.car', string='Snapshot Override Car')
    snapshot_car_brand_name = fields.Char(string='Car Brand')
    snapshot_car_model_name = fields.Char(string='Car Model')
    snapshot_car_chassis = fields.Char(string='Chassis')
    
    snapshot_payment_type = fields.Selection([
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('card', 'Card'),
        ('cash', 'Cash'),
        ('link_payment', 'Link Payment'),
        ('mix', 'Mixed'),
        ('cash_on_delivery', 'Cash on Delivery')
    ], string='Payment Type')

    snapshot_cod_payment_method = fields.Selection([
        ('collected_by_delivery', 'Collected by Delivery Person'),
        ('direct_payment_shop', 'Direct Customer Payment')
    ], string='COD Payment Method')
    
    snapshot_payment_cash = fields.Float(string='Cash Amount')
    snapshot_payment_card = fields.Float(string='Card Amount')
    snapshot_payment_bank_transfer = fields.Float(string='Bank Transfer Amount')
    snapshot_payment_link = fields.Float(string='Link Payment Amount')
    snapshot_payment_cod = fields.Float(string='Cash on Delivery Amount')
    snapshot_payment_cheque = fields.Float(string='Cheque Amount')
    snapshot_courier_charges = fields.Float(string='Courier Charges')
    snapshot_receipt_ref = fields.Char(string='Receipt Reference')

    snapshot_delivery_type = fields.Selection([
        ('courier', 'Delivery through Courier by Us'),
        ('self_pickup', 'Pickup from Shop by Customer'),
        ('free_delivery', 'Delivery from Us - Free Delivery'),
        ('customer_paid_courier', 'Customer Paid Courier'),
    ], string='Delivery Type')
    
    snapshot_delivering_user_id = fields.Many2one(
        'res.users',
        string='Snapshot Delivering User',
    )
    
    #snapshot_payment_terms = fields.Selection([
     #   ('0_payed', 'Pay at Delivery (100%)'),
      #  ('50_payed', '50% Advance Payment Balance with Delivery'),
       # ('75_payed', '75% Payment Terms'),
        #('100_payed', '100% Full Payment'),
    #], string='Payment Terms')

    snapshot_courier_partner = fields.Many2one('crm.courier.partner', string='Courier Partner')

    # Snapshot Fields - Banking
    snapshot_banking_profile_id = fields.Many2one('crm.banking.profile', string='Snapshot Banking Profile')
    snapshot_bank_name = fields.Char(string='Bank Name')
    snapshot_account_holder_name = fields.Char(string='Account Holder Name')
    snapshot_account_name = fields.Char(string='Account Name')
    snapshot_account_currency_id = fields.Many2one('res.currency', string='Account Currency')
    snapshot_iban = fields.Char(string='IBAN')
    snapshot_bic_swift = fields.Char(string='BIC/SWIFT')
    snapshot_account_number = fields.Char(string='Account Number')
    snapshot_routing_code = fields.Char(string='Routing Code')

    snapshot_discount_type = fields.Selection([
        ('off', 'OFF (No Discount)'),
        ('percentage', 'Percentage Discount'),
        ('fixed', 'Fixed Amount Discount (on total)'),
        ('line', 'Discount one by one product'),
    ], string='Discount Type')
    snapshot_discount_percentage = fields.Float(string='Discount %')
    snapshot_discount_fixed_amount = fields.Float(string='Fixed Discount Amount (Total)')

    snapshot_sub_total = fields.Float(string='Sub Total')
    snapshot_discount_amount = fields.Float(string='Discount Amount')
    snapshot_sub_total_after_discount = fields.Float(string='Subtotal After Discount')
    snapshot_vat_amount = fields.Float(string='VAT 5%')
    snapshot_grand_total = fields.Float(string='Grand Total')
    snapshot_payment_receipt_amount = fields.Float(string='Payment Receipt Amount')
    snapshot_balance_due = fields.Float(string='Balance Due')
    snapshot_cost = fields.Float(string='Cost')
    snapshot_terms_id = fields.Many2one('reporting.terms', string='Snapshot Terms')
    
    snapshot_line_ids = fields.One2many(
        'crm.temporary.invoice.reset.request.line',
        'request_id',
        string='Snapshot Lines'
    )

    # Difference Indicators (computed)
    diff_name = fields.Char(compute='_compute_diffs')
    diff_invoice_date = fields.Char(compute='_compute_diffs')
    diff_salesperson_name = fields.Char(compute='_compute_diffs')
    diff_customer_name = fields.Char(compute='_compute_diffs')
    diff_trn = fields.Char(compute='_compute_diffs')
    diff_phone = fields.Char(compute='_compute_diffs')
    diff_address = fields.Char(compute='_compute_diffs')
    diff_override_car_id = fields.Char(compute='_compute_diffs')
    diff_car_brand_name = fields.Char(compute='_compute_diffs')
    diff_car_model_name = fields.Char(compute='_compute_diffs')
    diff_car_chassis = fields.Char(compute='_compute_diffs')
    diff_payment_type = fields.Char(compute='_compute_diffs')
    diff_cod_payment_method = fields.Char(compute='_compute_diffs')
    diff_payment_cash = fields.Char(compute='_compute_diffs')
    diff_payment_card = fields.Char(compute='_compute_diffs')
    diff_payment_bank_transfer = fields.Char(compute='_compute_diffs')
    diff_payment_link = fields.Char(compute='_compute_diffs')
    diff_payment_cod = fields.Char(compute='_compute_diffs')
    diff_payment_cheque = fields.Char(compute='_compute_diffs')
    diff_courier_charges = fields.Char(compute='_compute_diffs')
    diff_receipt_ref = fields.Char(compute='_compute_diffs')
    diff_delivery_type = fields.Char(compute='_compute_diffs')
    diff_delivering_user_id = fields.Char(compute='_compute_diffs')
    #diff_payment_terms = fields.Char(compute='_compute_diffs')
    diff_courier_partner = fields.Char(compute='_compute_diffs')
    diff_discount_type = fields.Char(compute='_compute_diffs')
    diff_discount_percentage = fields.Char(compute='_compute_diffs')
    diff_discount_fixed_amount = fields.Char(compute='_compute_diffs')
    diff_sub_total = fields.Char(compute='_compute_diffs')
    diff_discount_amount = fields.Char(compute='_compute_diffs')
    diff_sub_total_after_discount = fields.Char(compute='_compute_diffs')
    diff_vat_amount = fields.Char(compute='_compute_diffs')
    diff_grand_total = fields.Char(compute='_compute_diffs')
    diff_payment_receipt_amount = fields.Char(compute='_compute_diffs')
    diff_balance_due = fields.Char(compute='_compute_diffs')
    diff_cost = fields.Char(compute='_compute_diffs')
    diff_terms_id = fields.Char(compute='_compute_diffs')
    
    # Difference Indicators - Banking
    diff_banking_profile_id = fields.Char(compute='_compute_diffs')
    diff_bank_name = fields.Char(compute='_compute_diffs')
    diff_account_holder_name = fields.Char(compute='_compute_diffs')
    diff_account_name = fields.Char(compute='_compute_diffs')
    diff_account_currency_id = fields.Char(compute='_compute_diffs')
    diff_iban = fields.Char(compute='_compute_diffs')
    diff_bic_swift = fields.Char(compute='_compute_diffs')
    diff_account_number = fields.Char(compute='_compute_diffs')
    diff_routing_code = fields.Char(compute='_compute_diffs')

    @api.depends('invoice_id', 'state', 'invoice_id.name', 'invoice_id.customer_name')
    def _compute_diffs(self):
        for rec in self:
            inv = rec.invoice_id
            def d(s_val, i_val):
                return '*' if str(s_val) != str(i_val) else ''
            
            rec.diff_name = d(rec.snapshot_name, inv.name)
            rec.diff_invoice_date = d(rec.snapshot_invoice_date, inv.invoice_date)
            rec.diff_salesperson_name = d(rec.snapshot_salesperson_name, inv.salesperson_id.name)
            rec.diff_customer_name = d(rec.snapshot_customer_name, inv.customer_name)
            rec.diff_trn = d(rec.snapshot_trn, inv.TRN)
            rec.diff_phone = d(rec.snapshot_phone, inv.phone)
            rec.diff_address = d(rec.snapshot_address, inv.address)
            rec.diff_override_car_id = d(rec.snapshot_override_car_id.id, inv.override_car_id.id)
            rec.diff_car_brand_name = d(rec.snapshot_car_brand_name, inv.car_brand_name)
            rec.diff_car_model_name = d(rec.snapshot_car_model_name, inv.car_model_name)
            rec.diff_car_chassis = d(rec.snapshot_car_chassis, inv.car_chassis)
            rec.diff_payment_type = d(rec.snapshot_payment_type, inv.payment_type)
            rec.diff_cod_payment_method = d(rec.snapshot_cod_payment_method, inv.cod_payment_method)
            rec.diff_payment_cash = d(round(rec.snapshot_payment_cash, 2), round(inv.payment_cash, 2))
            rec.diff_payment_card = d(round(rec.snapshot_payment_card, 2), round(inv.payment_card, 2))
            rec.diff_payment_bank_transfer = d(round(rec.snapshot_payment_bank_transfer, 2), round(inv.payment_bank_transfer, 2))
            rec.diff_payment_link = d(round(rec.snapshot_payment_link, 2), round(inv.payment_link, 2))
            rec.diff_payment_cod = d(round(rec.snapshot_payment_cod, 2), round(inv.payment_cod, 2))
            rec.diff_payment_cheque = d(round(rec.snapshot_payment_cheque, 2), round(inv.payment_cheque, 2))
            rec.diff_courier_charges = d(round(rec.snapshot_courier_charges, 2), round(inv.courier_charges, 2))
            rec.diff_receipt_ref = d(rec.snapshot_receipt_ref, inv.receipt_ref)
            rec.diff_delivery_type = d(rec.snapshot_delivery_type, inv.delivery_type)
            rec.diff_delivering_user_id = d(rec.snapshot_delivering_user_id.id, inv.delivering_user_id.id)
            #rec.diff_payment_terms = d(rec.snapshot_payment_terms, inv.payment_terms)
            rec.diff_courier_partner = d(rec.snapshot_courier_partner, inv.courier_partner)
            rec.diff_discount_type = d(rec.snapshot_discount_type, inv.discount_type)
            rec.diff_discount_percentage = d(round(rec.snapshot_discount_percentage, 4), round(inv.discount_percentage, 4))
            rec.diff_discount_fixed_amount = d(round(rec.snapshot_discount_fixed_amount, 2), round(inv.discount_fixed_amount, 2))
            rec.diff_sub_total = d(round(rec.snapshot_sub_total, 2), round(inv.sub_total, 2))
            rec.diff_discount_amount = d(round(rec.snapshot_discount_amount, 2), round(inv.discount_amount, 2))
            rec.diff_sub_total_after_discount = d(round(rec.snapshot_sub_total_after_discount, 2), round(inv.sub_total_after_discount, 2))
            rec.diff_vat_amount = d(round(rec.snapshot_vat_amount, 2), round(inv.vat_amount, 2))
            rec.diff_grand_total = d(round(rec.snapshot_grand_total, 2), round(inv.grand_total, 2))
            rec.diff_payment_receipt_amount = d(round(rec.snapshot_payment_receipt_amount, 2), round(inv.payment_receipt_amount, 2))
            rec.diff_balance_due = d(round(rec.snapshot_balance_due, 2), round(inv.balance_due, 2))
            rec.diff_cost = d(round(rec.snapshot_cost, 2), round(inv.cost, 2))
            rec.diff_terms_id = d(rec.snapshot_terms_id.id, inv.terms_id.id)
            rec.diff_banking_profile_id = d(rec.snapshot_banking_profile_id.id, inv.banking_profile_id.id)
            rec.diff_bank_name = d(rec.snapshot_bank_name, inv.bank_name)
            rec.diff_account_holder_name = d(rec.snapshot_account_holder_name, inv.account_holder_name)
            rec.diff_account_name = d(rec.snapshot_account_name, inv.account_name)
            rec.diff_account_currency_id = d(rec.snapshot_account_currency_id.id, inv.account_currency_id.id)
            rec.diff_iban = d(rec.snapshot_iban, inv.iban)
            rec.diff_bic_swift = d(rec.snapshot_bic_swift, inv.bic_swift)
            rec.diff_account_number = d(rec.snapshot_account_number, inv.account_number)
            rec.diff_routing_code = d(rec.snapshot_routing_code, inv.routing_code)

    def action_approve(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_("Only administrators can approve reset requests."))
        for rec in self:
            inv = rec.invoice_id
            # Capture Snapshot
            snapshot_vals = {
                'snapshot_name': inv.name,
                'snapshot_invoice_date': inv.invoice_date,
                'snapshot_salesperson_name': inv.salesperson_id.name,
                'snapshot_customer_name': inv.customer_name,
                'snapshot_trn': inv.TRN,
                'snapshot_phone': inv.phone,
                'snapshot_address': inv.address,
                'snapshot_street': inv.street,
                'snapshot_city': inv.city,
                'snapshot_state_id': inv.state_id.id,
                'snapshot_country_id': inv.country_id.id,
                'snapshot_override_car_id': inv.override_car_id.id,
                'snapshot_car_brand_name': inv.car_brand_name,
                'snapshot_car_model_name': inv.car_model_name,
                'snapshot_car_chassis': inv.car_chassis,
                'snapshot_payment_type': inv.payment_type,
                'snapshot_cod_payment_method': inv.cod_payment_method,
                'snapshot_payment_cash': inv.payment_cash,
                'snapshot_payment_card': inv.payment_card,
                'snapshot_payment_bank_transfer': inv.payment_bank_transfer,
                'snapshot_payment_link': inv.payment_link,
                'snapshot_payment_cod': inv.payment_cod,
                'snapshot_payment_cheque': inv.payment_cheque,
                'snapshot_courier_charges': inv.courier_charges,
                'snapshot_receipt_ref': inv.receipt_ref,
                'snapshot_delivery_type': inv.delivery_type,
                'snapshot_delivering_user_id': inv.delivering_user_id.id,
                #snapshot_payment_terms': inv.payment_terms,
                'snapshot_courier_partner': inv.courier_partner.id,
                'snapshot_banking_profile_id': inv.banking_profile_id.id,
                'snapshot_bank_name': inv.bank_name,
                'snapshot_account_holder_name': inv.account_holder_name,
                'snapshot_account_name': inv.account_name,
                'snapshot_account_currency_id': inv.account_currency_id.id,
                'snapshot_iban': inv.iban,
                'snapshot_bic_swift': inv.bic_swift,
                'snapshot_account_number': inv.account_number,
                'snapshot_routing_code': inv.routing_code,
                'snapshot_discount_type': inv.discount_type,
                'snapshot_discount_percentage': inv.discount_percentage,
                'snapshot_discount_fixed_amount': inv.discount_fixed_amount,
                'snapshot_sub_total': inv.sub_total,
                'snapshot_discount_amount': inv.discount_amount,
                'snapshot_sub_total_after_discount': inv.sub_total_after_discount,
                'snapshot_vat_amount': inv.vat_amount,
                'snapshot_grand_total': inv.grand_total,
                'snapshot_payment_receipt_amount': inv.payment_receipt_amount,
                'snapshot_balance_due': inv.balance_due,
                'snapshot_cost': inv.cost,
                'snapshot_terms_id': inv.terms_id.id,
                'state': 'approved',
                'admin_user_id': self.env.user.id,
                'acceptance_date': fields.Datetime.now()
            }
            
            line_vals = []
            for line in inv.line_ids:
                line_vals.append((0, 0, {
                    'description': line.description,
                    'part_no': line.part_no,
                    'nature': line.nature,
                    'quantity': line.quantity,
                    'unit_price': line.unit_price,
                    'cost': line.cost,
                    'discount': line.discount,
                    'expected_delivery_date': line.expected_delivery_date,
                    'amount': line.amount,
                }))
            snapshot_vals['snapshot_line_ids'] = line_vals
            
            inv.status = 'draft'
            rec.write(snapshot_vals)

    def action_reject(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_("Only administrators can reject reset requests."))
        self.write({'state': 'rejected'})

class CrmTemporaryInvoiceResetRequestLine(models.Model):
    _name = 'crm.temporary.invoice.reset.request.line'
    _description = 'CRM Temporary Invoice Reset Request Line Snapshot'

    request_id = fields.Many2one('crm.temporary.invoice.reset.request', string='Reset Request', ondelete='cascade')
    description = fields.Char(string='Description')
    part_no = fields.Char(string='Part Number')
    nature = fields.Char(string='Nature')
    quantity = fields.Float(string='Quantity')
    unit_price = fields.Float(string='Unit Price')
    cost = fields.Float(string='Cost')
    discount = fields.Float(string='Discount (%)')
    expected_delivery_date = fields.Char(string='Expected Delivery')
    amount = fields.Float(string='Amount')

class CrmTemporaryInvoiceResetWizard(models.TransientModel):
    _name = 'crm.temporary.invoice.reset.wizard'
    _description = 'CRM Temporary Invoice Reset Wizard'

    invoice_id = fields.Many2one('crm.temporary.invoice', string='Invoice')
    reason = fields.Text(string='Reason', required=True)

    def action_confirm_request(self):
        self.env['crm.temporary.invoice.reset.request'].create({
            'invoice_id': self.invoice_id.id,
            'reason': self.reason,
            'request_user_id': self.env.user.id,
            'request_date': fields.Datetime.now(),
            'state': 'requested'
        })
        return {'type': 'ir.actions.act_window_close'}
