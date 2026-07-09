# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class CrmTemporaryInvoiceLine(models.Model):
    _name = 'crm.temporary.invoice.line'
    _description = 'CRM Temporary Invoice Line'

    invoice_id = fields.Many2one(
        'crm.temporary.invoice', 
        string='Invoice', 
        ondelete='cascade'
    )

    status = fields.Selection(related='invoice_id.status', string='Invoice Status', store=False)

    description = fields.Char(string='Description')
    part_no = fields.Char(string='Part Number')
    nature = fields.Char(string='Nature')
    quantity = fields.Float(string='Quantity', default=1.0)
    unit_price = fields.Float(string='Unit Price')
    cost = fields.Float(string='Cost')
    other_charges = fields.Float(string='Other Charges', default=0.0)
    discount = fields.Float(string='Discount (%)', default=0.0)
    car_brand_name = fields.Char(string='Car Brand')
    car_model_name = fields.Char(string='Car Model')
    expected_delivery_date = fields.Selection([
        ('in_stock', 'In Stock.'),
        ('3hours', '3 Hours after confirm.'),
        ('1_wd', '1 W/D after confirm.'),
        ('2_wd', '2 W/D after confirm.'),
        ('3_wd', '3 W/D after confirm.'),
        ('5_wd', '5 W/D after confirm.'),
        ('7_12_wd', '7-12 W/D after confirm.'),
        ('20_wd', '15-20 W/D after confirm.'),
        ('30_wd', '30 W/D after confirm.'),
    ], string='Expected Delivery')
    amount = fields.Float(string='Amount', compute='_compute_amount', store=True)

    @api.depends('quantity', 'unit_price', 'discount')
    def _compute_amount(self):
        for line in self:
            if line.discount > 0:
                price_after_discount = line.unit_price * (1 - (line.discount / 100.0))
            else:
                price_after_discount = line.unit_price
            line.amount = line.quantity * price_after_discount


class CrmTemporaryInvoice(models.Model):
    _name = 'crm.temporary.invoice'
    _description = 'CRM Temporary Invoice'
    _order = 'invoice_date desc, id desc'

    def _auto_init(self):
        # Handle field type change from Selection (varchar) to Many2one (int)
        self.env.cr.execute("""
            SELECT data_type 
            FROM information_schema.columns 
            WHERE table_name = 'crm_temporary_invoice' AND column_name = 'courier_partner'
        """)
        res = self.env.cr.fetchone()
        if res and res[0] == 'character varying':
            # Rename the old column to avoid conversion error
            self.env.cr.execute("ALTER TABLE crm_temporary_invoice RENAME COLUMN courier_partner TO courier_partner_legacy")
        return super()._auto_init()

    name = fields.Char(
        string='Invoice Number',
        required=True,
        copy=False,
        default=lambda self: _('New'),
    )
    terms_id = fields.Many2one(
        'reporting.terms',
        string='Terms & Conditions',
        domain="[('type', '=', 'invoice')]",
    )
    opportunity_id = fields.Many2one(
        'crm.lead',
        string='Opportunity',
        required=True,
        ondelete='cascade',
        domain=[('type', '=', 'opportunity')],
    )
    receipt_id = fields.Many2one(
        'payment.receipt',
        string='Receipt',
        compute='_compute_receipt_id',
        store=True,
        readonly=False,
    )
    salesperson_id = fields.Many2one(
        'res.users',
        string='Salesperson',
        required=True,
        default=lambda self: self.env.user,
        context={'active_test': False},
    )
    salesperson_display_name = fields.Char(
        string='Sales Person',
        compute='_compute_salesperson_display_name',
        store=False,
        readonly=True,
    )
    customer_name = fields.Char(string='Customer Name')
    title = fields.Many2one('res.partner.title', string='Customer Title')
    customer_name_edited_in_draft = fields.Boolean(
        string='Customer Name Edited in Draft',
        default=False,
    )
    TRN = fields.Char(string='TRN')
    phone = fields.Char(string='Phone')
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street2')
    city = fields.Char(string='City')
    state_id = fields.Many2one('res.country.state', string='State')
    zip = fields.Char(string='ZIP')
    country_id = fields.Many2one('res.country', string='Country')
    address = fields.Text(string='Address', compute='_compute_address')

    @api.depends('street', 'street2', 'city', 'state_id', 'zip', 'country_id')
    def _compute_address(self):
        for record in self:
            parts = [
                record.street,
                record.street2,
                record.city,
                record.state_id.name if record.state_id else '',
                record.zip,
                record.country_id.name if record.country_id else ''
            ]
            record.address = ', '.join(part for part in parts if part)

    car_brand_name = fields.Char(string='Car Brand')
    car_brand_logo = fields.Image(string='Car Brand Logo')
    banking_profile_id = fields.Many2one('crm.banking.profile', string='Banking Profile')
    bank_name = fields.Char(string='Bank Name')
    account_holder_name = fields.Char(string='Account Holder Name')
    account_name = fields.Char(string='Account Name')
    account_currency_id = fields.Many2one('res.currency', string='Account Currency')
    iban = fields.Char(string='IBAN')
    bic_swift = fields.Char(string='BIC/SWIFT')
    account_number = fields.Char(string='Account Number')
    routing_code = fields.Char(string='Routing Code')
    override_car_id = fields.Many2one('customer.car', string='Override Car')
    car_model_name = fields.Char(string='Car Model')
    car_chassis = fields.Char(string='Chassis')
    
    show_car_details = fields.Boolean(string='Show Car Details', default=True)
    show_car_brand_column = fields.Boolean(string='Show Car Brand', default=True)
    show_car_model_column = fields.Boolean(string='Show Car Model', default=True)
    show_chassis_column = fields.Boolean(string='Show Chassis', default=True)
    show_reference_column = fields.Boolean(string='Show Reference', default=True)
    show_nature_of_part_column = fields.Boolean(string='Show Nature of Part', default=True)
    show_header_banner = fields.Boolean(string='Show Header with Banner', default=True)
    apply_vat_for_usd = fields.Boolean(
        string='Apply VAT when Currency is USD',
        default=True,
        help='When enabled, VAT will be calculated even when the currency is USD'
    )
    print_currency = fields.Selection([
        ('USD', 'USD'),
        ('AED', 'AED')
    ], string='Print Currency', default='AED')
    opportunity_currency = fields.Selection(
        related='opportunity_id.custom_currency',
        string='Opportunity Currency',
        store=True,
        readonly=True,
    )
    is_preview = fields.Boolean(string='Is Preview', default=False)
    active = fields.Boolean(string='Active', default=True)

    discount_type = fields.Selection(
        [
            ('off', 'OFF (No Discount)'),
            ('percentage', 'Percentage Discount'),
            ('fixed', 'Fixed Amount Discount (on total)'),
            ('line', 'Discount one by one product'),
        ],
        string='Discount Type',
        default='off',
    )

    discount_percentage = fields.Float(string='Discount %', default=0.0)
    discount_fixed_amount = fields.Float(string='Fixed Discount Amount (Total)', default=0.0)

    invoice_date = fields.Date(string='Invoice Date', default=fields.Date.context_today)
    
    payment_type = fields.Selection(
        [
            ('bank_transfer', 'Bank Transfer'),
            ('cheque', 'Cheque'),
            ('card', 'Card'),
            ('cash', 'Cash'),
            ('link_payment', 'Link Payment'),
            ('mix', 'Mixed'),
            ('cash_on_delivery', 'Cash on Delivery')
        ],
        string='Payment Type',
        required=True,
        default='cash'
    )

    cod_payment_method = fields.Selection(
        [
            ('collected_by_delivery', 'Collected by Delivery Person'),
            ('direct_payment_shop', 'Direct Customer Payment')
        ],
        string='COD Payment Method',
        default='collected_by_delivery',
        required=True
    )
    
    payment_cash = fields.Float(string='Cash Amount', default=0.0)
    payment_card = fields.Float(string='Card Amount', default=0.0)
    payment_bank_transfer = fields.Float(string='Bank Transfer Amount', default=0.0)
    payment_link = fields.Float(string='Link Payment Amount', default=0.0)
    payment_cod = fields.Float(string='Cash on Delivery Amount', default=0.0)
    payment_cheque = fields.Float(string='Cheque Amount', default=0.0)
    courier_charges = fields.Float(string='Courier Charges', default=0.0)
    receipt_ref = fields.Char(string='Receipt Reference')

    attachment_id = fields.Many2one('ir.attachment', string='Proposal Attachment')

    delivery_type = fields.Selection([
        ('free_delivery', 'Delivery from Us - Free Delivery'),
        ('courier', 'Delivery through Courier by Us'),
        ('customer_paid_courier', 'Customer Paid Courier'),
        ('self_pickup', 'Pickup from Shop by Customer'),
    ], string='Delivery Type', default='free_delivery', required=True)
    
    
    delivering_user_id = fields.Many2one(
        'res.users',
        string='Delivering User',
        help="The sales person responsible for delivering the order.",
    )

#    payment_terms = fields.Selection([
 #       ('0_payed', 'Pay at Delivery (100%)'),
  #      ('50_payed', '50% Advance Payment Balance with Delivery'),
   #     ('75_payed', '75% Payment Terms'),
    #    ('100_payed', '100% Full Payment'),
    #], string='Payment Terms', default='0_payed', required=True)

    courier_partner = fields.Many2one(
        'crm.courier.partner', 
        string='Courier Partner', 
        default=lambda self: self.env.ref('reporting.courier_dubai', raise_if_not_found=False),
        required=True
    )

    line_ids = fields.One2many(
        'crm.temporary.invoice.line',
        'invoice_id',
        string='Invoice Lines',
    )
    has_line_discount = fields.Boolean(
        string='Has Line Discount',
        compute='_compute_has_line_discount',
        store=False,
        readonly=True,
    )
    sub_total = fields.Float(
        string='Sub Total',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    discount_amount = fields.Float(
        string='Discount Amount',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    sub_total_after_discount = fields.Float(
        string='Subtotal After Discount',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    vat_amount = fields.Float(
        string='VAT 5%',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    vat_cost = fields.Float(
        string='Vat Cost 5%',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    other_charges = fields.Float(
        string='Other Charges',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    vat_price = fields.Float(
        string='Vat Price 5%',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    cost_after_vat = fields.Float(
        string='Cost After Vat',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    grand_total = fields.Float(
        string='Grand Total',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    aed_currency_id = fields.Many2one(
        'res.currency',
        string='AED Currency',
        compute='_compute_aed_currency_id',
        store=True,
        readonly=True,
    )
    display_currency_id = fields.Many2one(
        'res.currency',
        string='Display Currency',
        compute='_compute_display_currency_id',
        store=False,
        readonly=True,
        help='The currency to display in forms based on opportunity currency'
    )
    cost_aed = fields.Monetary(
        string='Cost AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    vat_cost_aed = fields.Monetary(
        #string='VAT AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    cost_after_vat_aed = fields.Monetary(
        string='Cost After Vat AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    sub_total_aed = fields.Monetary(
        string='Total Price Before Vat AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    discount_amount_aed = fields.Monetary(
        string='Discount AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    sub_total_after_discount_aed = fields.Monetary(
        string='Total Price After Discount AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    other_charges_aed = fields.Monetary(
        string='Other Charges AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    vat_price_aed = fields.Monetary(
        #string='VAT AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    grand_total_aed = fields.Monetary(
        string='Total Price AED',
        currency_field='aed_currency_id',
        compute='_compute_totals_aed',
        store=True,
        readonly=True,
    )
    cost = fields.Float(
        string='Cost',
        compute='_compute_totals',
        store=True,
        readonly=True,
    )
    payment_receipt_amount = fields.Float(
        string='Payment Receipt',
        compute='_compute_payment_receipt_amount',
        readonly=True,
    )
    payment_receipt_date = fields.Date(
        string='Payment Receipt Date',
        
        readonly=True,
    )
    balance_due = fields.Float(
        string='Balance Due',
        compute='_compute_balance_due',
        readonly=True,
    )

    expected_delivery_date = fields.Selection([
        ('custom', 'Custom'),
        ('3hours', '3 Hours after confirm.'),
        ('in_stock', 'In Stock.'),
        ('1_wd', '1 W/D after confirm.'),
        ('2_wd', '2 W/D after confirm.'),
        ('3_wd', '3 W/D after confirm.'),
        ('5_wd', '5 W/D after confirm.'),
        ('7_12_wd', '7-12 W/D after confirm.'),
        ('20_wd', '15-20 W/D after confirm.'),
        ('30_wd', '30 W/D after confirm.'),
    ], string='Expected Delivery', default='in_stock')

    expected_delivery_all = fields.Char(
        string='Expected Delivery (All)',
        compute='_compute_expected_delivery_all',
    )

    gross_value_aed = fields.Monetary(
        string='Gross Value',
        currency_field='aed_currency_id',
        compute='_compute_gross_value_aed',
        store=True,
        readonly=True
    )

    @api.depends('sub_total_aed', 'cost_aed')
    def _compute_gross_value_aed(self):
        for record in self:
            record.gross_value_aed = record.sub_total_aed - record.cost_aed


    @api.depends('expected_delivery_date', 'line_ids.expected_delivery_date')
    def _compute_expected_delivery_all(self):
        for rec in self:
            if rec.expected_delivery_date and rec.expected_delivery_date != 'custom':
                selection_dict = dict(self._fields['expected_delivery_date'].selection)
                rec.expected_delivery_all = selection_dict.get(rec.expected_delivery_date, '')
            else:
                # Filter out empty/False dates if necessary, or just check if all are same
                dates = rec.line_ids.mapped('expected_delivery_date')
                if dates and all(dates) and len(set(dates)) == 1:
                    date_key = dates[0]
                    selection_dict = dict(self.env['crm.temporary.invoice.line']._fields['expected_delivery_date'].selection)
                    rec.expected_delivery_all = selection_dict.get(date_key, '')
                else:
                    rec.expected_delivery_all = False

    snapshot_partner_id = fields.Many2one(
        'res.partner',
        compute='_compute_snapshot_partner',
        store=True,
        readonly=True,
    )
    partner_custom_type = fields.Selection(
        related='snapshot_partner_id.partner_custom_type',
        string='Customer Type',
        store=True,
        readonly=True,
    )
    is_company_type = fields.Boolean(string='Is Company Type', compute='_compute_is_company_type')
    is_person_type = fields.Boolean(string='Is Person Type', compute='_compute_is_person_type')

    contact_source_id = fields.Many2one(
        related='snapshot_partner_id.contact_source',
        string='Source',
        store=True,
        readonly=True,
    )


    part_numbers = fields.Char(
        string='Part Numbers',
        compute='_compute_part_numbers',
        store=True,
        help="Aggregated part numbers from invoice lines for searching and grouping."
    )

    status = fields.Selection([
        ('draft', 'Draft'),
        ('confirmed', 'Confirmed')
    ], string="Status", default='draft', required=True)

    reset_request_ids = fields.One2many(
        'crm.temporary.invoice.reset.request',
        'invoice_id',
        string='Reset Requests'
    )

    is_admin = fields.Boolean(compute='_compute_is_admin', store=False)

    product_name_display = fields.Selection(
            [('epc', 'EPC'), ('spare_name', 'Spare Parts Name')],
            string='Product Name Display',
            default='spare_name'
        )

    car_year = fields.Char(
        related='opportunity_id.first_car_year',
        string='Year',
        readonly=True,
    )

    @api.depends('partner_custom_type')
    def _compute_is_company_type(self):
        company_types = ['garage', 'whole_sales', 'company', 'wholesales']
        for rec in self:
            rec.is_company_type = rec.partner_custom_type in company_types

    @api.depends('partner_custom_type')
    def _compute_is_person_type(self):
        person_types = ['person', 'freelancer']
        for rec in self:
            rec.is_person_type = rec.partner_custom_type in person_types

    @api.depends_context('uid')
    def _compute_is_admin(self):
        is_user_admin = self.env.user.has_group('base.group_erp_manager')
        for record in self:
            record.is_admin = is_user_admin

    @api.constrains('payment_type', 'payment_cash', 'payment_card', 'payment_bank_transfer', 'payment_link', 'payment_cod', 'grand_total', 'sub_total_after_discount', 'vat_amount', 'courier_charges')
    def _check_payment_amounts(self):
        for record in self:
            if record.payment_type == 'mix':
                total_mixed = (
                    record.payment_cash + 
                    record.payment_card + 
                    record.payment_bank_transfer + 
                    record.payment_link + 
                    record.payment_cod +
                    record.payment_cheque
                )
                if total_mixed > record.grand_total + 0.01:
                    raise UserError(_("The total of individual payments (%.2f) cannot exceed the grand total (%.2f).") % (total_mixed, record.grand_total))

    def write(self, vals):
        is_admin = self.env.user.has_group('base.group_erp_manager')
        can_edit_confirmed = self.env.user.has_group('custom_contact_type.group_crm_invoice_edit_confirmed')
        
        ignored_keys = {'write_date', 'write_uid', '__last_update', 'active', 'attachment_id'}

        for record in self:
            if record.status == 'confirmed':
                changed_keys = set(vals.keys()) - ignored_keys
                if changed_keys and not is_admin and not can_edit_confirmed:
                    raise UserError(_("You do not have permission to edit a 'Confirmed' Invoice."))
                
        if vals and 'attachment_id' not in vals:
            changed_keys = set(vals.keys()) - ignored_keys
            if changed_keys and any(record.attachment_id for record in self):
                vals = dict(vals)
                vals['attachment_id'] = False

        if vals.get('customer_name') is not None:
            draft_records = self.filtered(lambda r: r.status == 'draft' and vals['customer_name'] != r.customer_name)
            if draft_records:
                vals = dict(vals)
                vals['customer_name_edited_in_draft'] = True

        return super().write(vals)

    def action_confirm(self):
        for record in self:
            record.status = 'confirmed'

    def action_reset_to_draft(self):
        return {
            'name': _('Reset to Draft Request'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.temporary.invoice.reset.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_invoice_id': self.id}
        }

    payment_details = fields.Char(
        string='Payment Details',
        compute='_compute_payment_details',
        help="Breakdown of mixed payment amounts."
    )

    @api.depends('payment_type', 'payment_cash', 'payment_card', 'payment_bank_transfer', 'payment_link', 'payment_cod', 'payment_cheque')
    def _compute_payment_details(self):
        for rec in self:
            if rec.payment_type == 'mix':
                details = []
                if rec.payment_cash: details.append(f"Cash: {rec.payment_cash:.2f}")
                if rec.payment_card: details.append(f"Card: {rec.payment_card:.2f}")
                if rec.payment_bank_transfer: details.append(f"Bank: {rec.payment_bank_transfer:.2f}")
                if rec.payment_link: details.append(f"Link: {rec.payment_link:.2f}")
                if rec.payment_cod: details.append(f"COD: {rec.payment_cod:.2f}")
                if rec.payment_cheque: details.append(f"Cheque: {rec.payment_cheque:.2f}")
                rec.payment_details = ", ".join(details)
            else:
                rec.payment_details = ""

    @api.depends('line_ids.part_no')
    def _compute_part_numbers(self):
        for inv in self:
            part_nos = inv.line_ids.mapped('part_no')
            inv.part_numbers = ', '.join(filter(None, part_nos))

    @api.onchange('delivery_type')
    def _onchange_delivery_type(self):
        if self.delivery_type != 'courier':
            self.courier_charges = 0.0


    @api.constrains('delivery_type', 'courier_charges')
    def _check_courier_charges(self):
        for record in self:
            if (
                record.delivery_type == 'courier'
                and record.courier_charges <= 0
            ):
                raise ValidationError(
                    _(
                        "Courier Charges must be greater than 0 when selecting Delivery through Courier."
                    )
            )

    @api.onchange('payment_type','payment_cash','payment_card','payment_bank_transfer','payment_link','payment_cod','payment_cheque','grand_total','sub_total_after_discount','vat_amount','courier_charges')
    def _onchange_payment_mismatch_notification(self):
        if self.payment_type == 'mix':
            total_payment = (
                self.payment_cash +
                self.payment_card +
                self.payment_bank_transfer +
                self.payment_link +
                self.payment_cod+
                self.payment_cheque
            )

            if abs(total_payment - self.grand_total) > 0.01:
                return {
                    'warning': {
                        'title': _('Payment Amount Mismatch'),
                        'message': _(
                            'The sum of mixed payments (%.2f) must equal the grand total (%.2f).'
                        ) % (total_payment, self.grand_total),
                    }
                }

    @api.depends('opportunity_id', 'opportunity_id.partner_id', 'opportunity_id.partner_id.commercial_partner_id')
    def _compute_snapshot_partner(self):
        for rec in self:
            opp = rec.opportunity_id
            partner = opp.partner_id if opp else False
            if partner:
                rec.snapshot_partner_id = partner.commercial_partner_id or partner
            else:
                rec.snapshot_partner_id = False

    @api.depends('salesperson_id', 'opportunity_id', 'opportunity_id.user_id', 'create_uid')
    def _compute_salesperson_display_name(self):
        for rec in self:
            user = rec.salesperson_id or rec.opportunity_id.user_id or rec.create_uid
            rec.salesperson_display_name = user.name if user else ''

    @api.depends('line_ids.discount')
    def _compute_has_line_discount(self):
        for inv in self:
            inv.has_line_discount = any((line.discount or 0.0) > 0.0 for line in inv.line_ids)

    @api.depends('line_ids.amount', 'line_ids.cost', 'line_ids.quantity', 'line_ids.unit_price', 'line_ids.discount', 'discount_type', 'discount_percentage', 'discount_fixed_amount', 'courier_charges', 'opportunity_id.custom_currency', 'apply_vat_for_usd')
    def _compute_totals(self):
        for inv in self:
            inv.cost = sum(line.cost * line.quantity for line in inv.line_ids)
            inv.other_charges = sum(line.other_charges for line in inv.line_ids)
            sub = 0.0
            for line in inv.line_ids:
                qty = line.quantity or 0.0
                unit_price = line.unit_price or 0.0
                disc = line.discount or 0.0
                price_after_discount = unit_price * (1 - (max(0.0, disc) / 100.0))
                sub += qty * price_after_discount

            discount_amount = 0.0
            if inv.discount_type == 'percentage':
                discount_amount = sub * (inv.discount_percentage or 0.0) / 100.0
            elif inv.discount_type == 'fixed':
                discount_amount = inv.discount_fixed_amount or 0.0

            discount_amount = max(0.0, min(sub, discount_amount))
            
            # Determine if VAT should be applied
            # VAT is applied by default unless currency is USD and apply_vat_for_usd is False
            should_apply_vat = True
            if inv.opportunity_id and inv.opportunity_id.custom_currency == 'USD' and not inv.apply_vat_for_usd:
                should_apply_vat = False
            
            inv.sub_total = sub
            inv.discount_amount = discount_amount
            inv.sub_total_after_discount = sub - discount_amount
            
            if should_apply_vat:
                inv.vat_amount = inv.sub_total_after_discount * 0.05
                inv.vat_price = inv.vat_amount
                inv.vat_cost = inv.cost * 0.05
                inv.cost_after_vat = inv.cost + (inv.cost * 0.05)
            else:
                inv.vat_amount = 0.0
                inv.vat_price = 0.0
                inv.vat_cost = 0.0
                inv.cost_after_vat = inv.cost
            
            inv.grand_total = inv.sub_total_after_discount + inv.vat_amount + inv.courier_charges

    @api.depends('opportunity_id.custom_currency', 'opportunity_id.exchange_rate')
    def _compute_aed_currency_id(self):
        aed_currency = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for inv in self:
            inv.aed_currency_id = aed_currency.id if aed_currency else False

    @api.depends('opportunity_id.custom_currency')
    def _compute_display_currency_id(self):
        """Compute display currency based on opportunity currency"""
        usd_currency = self.env['res.currency'].search([('name', '=', 'USD')], limit=1)
        aed_currency = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for inv in self:
            if inv.opportunity_id and inv.opportunity_id.custom_currency == 'USD':
                inv.display_currency_id = usd_currency.id if usd_currency else False
            else:
                inv.display_currency_id = aed_currency.id if aed_currency else False

    @api.depends(
        'cost',
        'vat_cost',
        'cost_after_vat',
        'sub_total',
        'discount_amount',
        'sub_total_after_discount',
        'vat_price',
        'grand_total',
        'opportunity_id.custom_currency',
        'opportunity_id.exchange_rate',
    )
    def _compute_totals_aed(self):
        for inv in self:
            if inv.opportunity_id and inv.opportunity_id.custom_currency == 'USD' and inv.opportunity_id.exchange_rate:
                rate = inv.opportunity_id.exchange_rate
            else:
                rate = 1.0

            inv.cost_aed = (inv.cost or 0.0) * rate
            inv.vat_cost_aed = (inv.vat_cost or 0.0) * rate
            inv.other_charges_aed = (inv.other_charges or 0.0) * rate
            inv.cost_after_vat_aed = (inv.cost_after_vat or 0.0) * rate
            inv.sub_total_aed = (inv.sub_total or 0.0) * rate
            inv.discount_amount_aed = (inv.discount_amount or 0.0) * rate
            inv.sub_total_after_discount_aed = (inv.sub_total_after_discount or 0.0) * rate
            inv.vat_price_aed = (inv.vat_price or 0.0) * rate
            inv.grand_total_aed = (inv.grand_total or 0.0) * rate

    @api.depends('opportunity_id')
    def _compute_receipt_id(self):
        for record in self:
            if record.opportunity_id:
                receipt = self.env['payment.receipt'].search([
                    ('opportunity_id', '=', record.opportunity_id.id)
                ], limit=1)
                record.receipt_id = receipt
            else:
                record.receipt_id = False

    @api.depends('opportunity_id')
    def _compute_payment_receipt_amount(self):
        """Compute total payment receipt amount for the opportunity."""
        for record in self:
            if not record.opportunity_id:
                record.payment_receipt_amount = 0.0
                continue
            
            payment_receipts = self.env['payment.receipt'].search([
                ('opportunity_id', '=', record.opportunity_id.id),
                ('state', '=', 'posted')
            ])
            record.payment_receipt_amount = sum(receipt.amount for receipt in payment_receipts)

    @api.depends('grand_total', 'payment_receipt_amount')
    def _compute_balance_due(self):
        for invoice in self:
            invoice.balance_due = max(0.0, invoice.grand_total - invoice.payment_receipt_amount)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code('crm.temporary.invoice') or _('New')
        return super().create(vals_list)

    @api.model
    def _get_car_snapshot_from_lead(self, lead):
        need_cars = lead.customer_need_line_ids.mapped('car_id').filtered(lambda c: c)
        if len(need_cars) > 1:
            return {'car_brand_name': 'N/A', 'car_brand_logo': False, 'car_model_name': 'N/A', 'car_chassis': 'N/A', 'show_car_details': True}
        car = need_cars[0] if len(need_cars) == 1 else (lead.selected_customer_car_id or (lead.customer_need_line_ids[0].car_id if lead.customer_need_line_ids and hasattr(lead.customer_need_line_ids[0], 'car_id') else False))
        if car:
            return {
                'car_brand_name': car.brand_id.name if car.brand_id else '',
                'car_brand_logo': car.brand_id.logo if car.brand_id else False,
                'car_model_name': car.model_id.name if car.model_id else '',
                'car_chassis': car.vin or '',
                'show_car_details': True,
            }
        return {'car_brand_name': '', 'car_brand_logo': False, 'car_model_name': '', 'car_chassis': '', 'show_car_details': False}

    def _prepare_from_lead(self, lead):
        car_snap = self._get_car_snapshot_from_lead(lead)
        return {
            'opportunity_id': lead.id,
            'salesperson_id': lead.user_id.id if lead.user_id else self.env.user.id,
            'customer_name': lead.partner_id.name if lead.partner_id else (lead.contact_name or lead.name),
            'TRN': f"TRN: {lead.partner_id.trn}" if lead.partner_id and lead.partner_id.trn else '',
            'phone': lead.mobile or lead.phone or '',
            'street': lead.street or '',
            'street2': lead.street2 or '',
            'city': lead.city or '',
            'state_id': lead.state_id.id if lead.state_id else False,
            'zip': lead.zip or '',
            'country_id': lead.country_id.id if lead.country_id else False,
            'car_brand_name': car_snap['car_brand_name'],
            'car_brand_logo': car_snap['car_brand_logo'],
            'car_model_name': car_snap['car_model_name'],
            'car_chassis': car_snap['car_chassis'],
            'show_car_details': car_snap['show_car_details'],
            'discount_type': lead.discount_type or 'percentage',
            'discount_percentage': lead.discount_percentage or 0.0,
            'discount_fixed_amount': lead.discount_fixed_amount or 0.0,
        }

    def _sync_lines_from_lead(self, lead):
        self.ensure_one()
        line_vals = []
        if hasattr(lead, 'customer_need_line_ids'):
            for need in lead.customer_need_line_ids:
                s_name = (need.spare_name_id.name if hasattr(need, 'spare_name_id') and need.spare_name_id else '') or (need.spare_name if hasattr(need, 'spare_name') else '')
                epc = need.epc if hasattr(need, 'epc') else ''
                desc = (epc if self.product_name_display == 'epc' else s_name) or (s_name if self.product_name_display == 'epc' else epc) or '-'
                line_vals.append((0, 0, {
                    'description': desc,
                    'part_no': getattr(need.reference, 'display_name', need.reference) or '',
                    'nature': need.get_nature_of_part_display() if hasattr(need, 'get_nature_of_part_display') else '',
                    'quantity': need.quantity or 1.0,
                    'unit_price': need.price or 0.0,
                    'cost': need.cost or 0.0,
                    'other_charges': need.other_charges or 0.0,
                    'discount': need.discount or 0.0,
                    'car_brand_name': need.car_brand_name,
                    'car_model_name': need.car_model_name,
                    'expected_delivery_date': need.expected_delivery_date,
                }))
            self.write({'line_ids': [(5, 0, 0)] + line_vals})
        car_snap = self._get_car_snapshot_from_lead(lead)
        self.write({'car_brand_name': car_snap['car_brand_name'], 'car_brand_logo': car_snap['car_brand_logo'], 'car_model_name': car_snap['car_model_name'], 'car_chassis': car_snap['car_chassis'], 'show_car_details': car_snap['show_car_details']})

    def get_or_create_for_lead(self, lead, payment_type):
        lead.ensure_one()
        existing = self.search([('opportunity_id', '=', lead.id)], limit=1)
        if existing:
            existing.write({'payment_type': payment_type, 'discount_type': lead.discount_type or 'percentage', 'discount_percentage': lead.discount_percentage or 0.0, 'discount_fixed_amount': lead.discount_fixed_amount or 0.0})
            existing._sync_lines_from_lead(lead)
            return existing
        vals = self._prepare_from_lead(lead)
        vals['payment_type'] = payment_type
        inv = self.create(vals)
        inv._sync_lines_from_lead(lead)
        return inv

    def action_report_crm_temporary_invoice(self):
        self.ensure_one()
        self._compute_totals()
        return self._queue_report_generation(is_preview=False)

    def action_preview_invoice(self):
        self.ensure_one()
        return self._queue_report_generation(is_preview=True)

    def action_download_invoice(self):
        self.ensure_one()
        return self._queue_report_generation(is_preview=False)

    def _queue_report_generation(self, is_preview=False):
        self.ensure_one()
        if self.attachment_id:
            return {'type': 'ir.actions.act_url', 'url': f'/web/content/{self.attachment_id.id}{"?download=true" if not is_preview else ""}', 'target': 'new' if is_preview else 'self'}
        matching_record = self._find_existing_matching_record(is_preview=is_preview)
        if matching_record and matching_record.attachment_id:
            self.write({'attachment_id': matching_record.attachment_id.id})
            return {'type': 'ir.actions.act_url', 'url': f'/web/content/{matching_record.attachment_id.id}{"?download=true" if not is_preview else ""}', 'target': 'new' if is_preview else 'self'}
        existing_task = self.env['report.generation.queue'].search([('res_model', '=', self._name), ('res_id', '=', self.id), ('report_name', '=', 'reporting.action_report_crm_temporary_invoice'), ('status', 'in', ['pending', 'processing'])], limit=1)
        if not existing_task:
            self.env['report.generation.queue'].create({
                'res_model': self._name,
                'res_id': self.id,
                'report_name': 'reporting.action_report_crm_temporary_invoice',
                'file_name': f"{'PREVIEW_' if is_preview else ''}Invoice_{self.name.replace('/', '_')}.pdf",
                'source': self.env.context.get('report_source', 'crm'),
            })
        else:
            return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': _('Already in Queue'), 'message': _('This report is already being generated. You will be notified when it is ready.'), 'type': 'warning', 'sticky': False}}
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': _('Report Queued'), 'message': _('Your report is being generated in the background. You will be notified when it is ready.'), 'type': 'info', 'sticky': False}}

    def _find_existing_matching_record(self, is_preview=True):
        self.ensure_one()
        records = self.search([('opportunity_id', '=', self.opportunity_id.id), ('is_preview', '=', is_preview), ('attachment_id', '!=', False), ('id', '!=', self.id)], order='id desc')
        for record in records:
            if (record.customer_name == self.customer_name and 
                (record.TRN or '') == (self.TRN or '') and 
                (record.phone or '') == (self.phone or '') and 
                (record.address or '') == (self.address or '') and 
                (record.car_brand_name or '') == (self.car_brand_name or '') and 
                (record.car_model_name or '') == (self.car_model_name or '') and 
                (record.car_chassis or '') == (self.car_chassis or '') and 
                record.payment_type == self.payment_type and 
                record.cod_payment_method == self.cod_payment_method and 
                abs(record.payment_cash - self.payment_cash) < 0.01 and 
                abs(record.payment_card - self.payment_card) < 0.01 and 
                abs(record.payment_bank_transfer - self.payment_bank_transfer) < 0.01 and 
                abs(record.payment_link - self.payment_link) < 0.01 and 
                abs(record.payment_cod - self.payment_cod) < 0.01 and 
                abs(record.payment_cheque - self.payment_cheque) < 0.01 and
                abs(record.courier_charges - self.courier_charges) < 0.01 and 
                record.delivery_type == self.delivery_type and 
                (record.delivering_user_id.id == self.delivering_user_id.id if self.delivery_type == 'free_delivery' else True) and
                record.courier_partner.id == self.courier_partner.id and
                record.show_car_details == self.show_car_details and 
                record.show_car_brand_column == self.show_car_brand_column and 
                record.show_car_model_column == self.show_car_model_column and 
                record.show_chassis_column == self.show_chassis_column and 
                record.show_reference_column == self.show_reference_column and 
                record.show_nature_of_part_column == self.show_nature_of_part_column and 
                record.product_name_display == self.product_name_display and 
                record.discount_type == self.discount_type and 
                abs(record.discount_percentage - self.discount_percentage) < 0.001 and 
                abs(record.discount_fixed_amount - self.discount_fixed_amount) < 0.01 and 
                abs(record.sub_total - self.sub_total) < 0.01 and 
                abs(record.discount_amount - self.discount_amount) < 0.01 and 
                abs(record.grand_total - self.grand_total) < 0.01):
                if len(record.line_ids) != len(self.line_ids): continue
                match = True
                for inv_line, self_line in zip(record.line_ids, self.line_ids):
                    if (inv_line.description != self_line.description or (inv_line.part_no or '') != (self_line.part_no or '') or (inv_line.nature or '') != (self_line.nature or '') or abs(inv_line.quantity - self_line.quantity) > 0.001 or abs(inv_line.unit_price - self_line.unit_price) > 0.01 or abs(inv_line.discount - self_line.discount) > 0.001 or abs(inv_line.cost - self_line.cost) > 0.01 or inv_line.expected_delivery_date != self_line.expected_delivery_date):
                        match = False
                        break
                if match: return record
        return False

    def _regenerate_attachment(self):
        self.ensure_one()
        import base64
        self._compute_totals()
        report = self.env.ref('reporting.action_report_crm_temporary_invoice')
        pdf_content, _pdf_type = self.env['ir.actions.report']._render_qweb_pdf(report.report_name, self.ids)
        attachment = self.env['ir.attachment'].create({'name': f"Invoice_{self.name.replace('/', '_')}.pdf", 'type': 'binary', 'datas': base64.b64encode(pdf_content), 'res_model': self._name, 'res_id': self.id, 'mimetype': 'application/pdf'})
        self.write({'attachment_id': attachment.id})
        return attachment

    def get_payment_type_label(self):
        self.ensure_one()
        return dict(self._fields['payment_type'].selection).get(self.payment_type, '')

    def action_archive(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_("Only administrators can archive records."))
        return super().action_archive()

    def action_unarchive(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_("Only administrators can unarchive records."))
        return super().action_unarchive()
