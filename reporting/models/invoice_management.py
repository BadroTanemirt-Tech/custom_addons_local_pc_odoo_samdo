import logging
import base64
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

class InvoiceManagementLine(models.Model):
    _name = 'invoice.management.line'
    _description = 'Proposal Line Snapshot'
    _order = 'sequence, id'

    management_id = fields.Many2one('invoice.management',string='Proposal',required=True,ondelete='cascade')
    sequence = fields.Integer(default=10)
    description = fields.Char(string='Description')
    part_no = fields.Char(string='Part Number')
    nature = fields.Char(string='Nature')
    quantity = fields.Float(string='Quantity', default=1.0)
    cost = fields.Float(string='Cost')
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='management_id.currency_id',
        store=True,
        readonly=True,
    )
    other_charges = fields.Monetary(string='Other Charges', currency_field='currency_id')
    unit_price = fields.Float(string='Unit Price')
    amount = fields.Float(string='Amount')
    car_brand_name = fields.Char(string='Car Brand')
    car_model_name = fields.Char(string='Car Model')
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
    ], string='Expected Delivery')

    @api.onchange('quantity', 'unit_price')
    def _onchange_qty_or_unit_price(self):
        """Keep amount aligned with qty * unit price when either changes."""
        for line in self:
            qty = line.quantity or 0.0
            unit_price = line.unit_price or 0.0
            line.amount = qty * unit_price

    @api.onchange('amount', 'quantity')
    def _onchange_amount_or_quantity(self):
        """When amount is edited manually, derive unit price from it."""
        for line in self:
            qty = line.quantity or 0.0
            if qty:
                line.unit_price = (line.amount or 0.0) / qty


class InvoiceManagement(models.Model):
    _name = 'invoice.management'
    _description = 'Invoice Management'
    _order = 'quotation_date desc'
    
    name = fields.Char(string='Proposal Number', required=True, readonly=True, copy=False, default=lambda self: _('New'))
    banking_profile_id = fields.Many2one('crm.banking.profile', string='Banking Profile')
    bank_name = fields.Char(string='Bank Name')
    account_holder_name = fields.Char(string='Account Holder Name')
    account_name = fields.Char(string='Account Name')
    account_currency_id = fields.Many2one('res.currency', string='Account Currency')
    iban = fields.Char(string='IBAN')
    bic_swift = fields.Char(string='BIC/SWIFT')
    account_number = fields.Char(string='Account Number')
    routing_code = fields.Char(string='Routing Code')
    quotation_number = fields.Char(string='Quotation N', readonly=True)
    terms_id = fields.Many2one('reporting.terms',string='Terms & Conditions',domain="[('type', '=', 'proposal')]")
    report_title = fields.Selection([
        ('quotation', 'Quotation'),
        ('proforma', 'Proforma Invoice'),
    ], string='Report Title', default='quotation', required=True)
    lead_id = fields.Many2one('crm.lead', required=True)
    user_id = fields.Many2one('res.users', context={'active_test': False})
    salesperson_display_user_id = fields.Many2one('res.users',compute='_compute_salesperson_display_user_id',store=False,readonly=True,context={'active_test': False})
    salesperson_display_name = fields.Char(string='Salesperson',compute='_compute_salesperson_display_name',store=False,readonly=True)
    line_ids = fields.One2many('invoice.management.line','management_id',string='Lines')
    sub_total = fields.Monetary(string='Sub Total',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    other_charges = fields.Monetary(string='Other Charges',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    discount_amount = fields.Monetary(string='Discount Amount',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    sub_total_after_discount = fields.Monetary(string='Subtotal After Discount',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    vat_amount = fields.Monetary(string='VAT 5%',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    vat_cost = fields.Monetary(string='Vat Cost 5%',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    vat_price = fields.Monetary(string='Vat Price 5%',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    cost_after_vat = fields.Monetary(string='Cost After Vat',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True,default=0.0)
    customer_name = fields.Char(string='Customer Name', required=True)
    title = fields.Many2one('res.partner.title', string='Customer Title')
    mobile = fields.Char(string='Phone')
    country_id = fields.Many2one('res.country', string='Country')
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street2')
    city = fields.Char(string='City')
    state_id = fields.Many2one('res.country.state', string='State')
    zip = fields.Char(string='ZIP')
    customer_address = fields.Text(string='Full Address', compute='_compute_customer_address')
    quotation_date = fields.Datetime(string='Proposal Date', required=True)
    expected_delivery_date = fields.Selection([
        ('custom', 'Custom'),
        ('in_stock', 'In Stock.'),
        ('3hours', '3 Hours after confirm.'),
        ('1_wd', '1 W/D after confirm.'),
        ('2_wd', '2 W/D after confirm.'),
        ('3_wd', '3 W/D after confirm.'),
        ('5_wd', '5 W/D after confirm.'),
        ('7_12_wd', '7-12 W/D after confirm.'),
        ('20_wd', '15-20 W/D after confirm.'),
        ('30_wd', '30 W/D after confirm.'),
    ], string='Expected Delivery',required=True, default='in_stock')
    expected_delivery_all = fields.Char(string='Expected Delivery (All)',compute='_compute_expected_delivery_all')
    car_brand_name = fields.Char(string='Car Brand')
    car_brand_logo = fields.Image(string='Car Brand Logo')
    override_car_id = fields.Many2one('customer.car', string='Override Car')
    car_model_name = fields.Char(string='Car Model')
    car_chassis = fields.Char(string='Chassis')
    total_price = fields.Monetary(string='Grand Total',currency_field='currency_id',compute='_compute_totals',store=True,readonly=True)
    total_cost = fields.Monetary(string='Total Cost',currency_field='currency_id',compute='_compute_totals',store=True, readonly=True)
    currency_id = fields.Many2one('res.currency', string='Currency')
    display_currency_id = fields.Many2one(
        'res.currency',
        string='Display Currency',
        compute='_compute_display_currency_id',
        store=False,
        readonly=True,
        help='The currency to display in forms based on opportunity currency'
    )
    print_currency = fields.Selection([
        ('USD', 'USD'),
        ('AED', 'AED')
    ], string='Print Currency', default='AED')
    opportunity_currency = fields.Selection(
        related='lead_id.custom_currency',
        string='Opportunity Currency',
        store=True,
        readonly=True,
    )
    aed_currency_id = fields.Many2one('res.currency',string='AED Currency',compute='_compute_aed_currency_id',store=True,readonly=True)
    total_cost_aed = fields.Monetary(string='Total Cost AED',currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    vat_cost_aed = fields.Monetary(currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    cost_after_vat_aed = fields.Monetary(string='Cost After Vat AED',currency_field='aed_currency_id',compute='_compute_totals_aed',store=True, readonly=True)
    sub_total_aed = fields.Monetary(string='Total Price Before Vat AED',currency_field='aed_currency_id',compute='_compute_totals_aed', store=True,readonly=True)
    discount_amount_aed = fields.Monetary(string='Discount AED', currency_field='aed_currency_id', compute='_compute_totals_aed', store=True, readonly=True)
    sub_total_after_discount_aed = fields.Monetary(string='Total Price After Discount AED',currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    vat_price_aed = fields.Monetary(currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    total_price_aed = fields.Monetary(string='Total Price AED',currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    other_charges_aed = fields.Monetary(string='Other Charges AED',currency_field='aed_currency_id',compute='_compute_totals_aed',store=True,readonly=True)
    attachment_id = fields.Many2one('ir.attachment', string='Proposal Attachment')
    is_preview = fields.Boolean(string='Is Preview', default=False)
    active = fields.Boolean(string='Active', default=True)
    show_reference_column = fields.Boolean(string='Show Reference', default=True)
    show_nature_of_part_column = fields.Boolean(string='Show Nature of Part', default=True)
    show_car_brand_column = fields.Boolean(string='Show Car Brand', default=False)
    show_car_model_column = fields.Boolean(string='Show Car Model', default=False)
    show_chassis_column = fields.Boolean(string='Show Chassis', default=False)
    show_header_banner = fields.Boolean(string='Show Header with Banner', default=True)
    apply_vat_for_usd = fields.Boolean(string='Apply VAT when Currency is USD',default=True,help='When enabled, VAT will be calculated even when the currency is USD')
    opportunity_id = fields.Many2one('crm.lead',string='Opportunity',required=True,ondelete='cascade',domain=[('type', '=', 'opportunity')])
    payment_type = fields.Selection([
        ('bank_transfer', 'Bank Transfer'),
        ('card', 'Card'),
        ('cash', 'Cash'),
        ('link_payment', 'Link Payment')
    ], string="Payment Type")
    snapshot_partner_id = fields.Many2one('res.partner',compute='_compute_snapshot_partner',store=True,readonly=True)
    partner_custom_type = fields.Selection(related='snapshot_partner_id.partner_custom_type',string='Customer Type',store=True,readonly=True)
    is_company_type = fields.Boolean(string='Is Company Type', compute='_compute_is_company_type')
    is_person_type = fields.Boolean(string='Is Person Type', compute='_compute_is_person_type')
    is_admin = fields.Boolean(compute='_compute_is_admin', store=False)
    contact_source_id = fields.Many2one(related='snapshot_partner_id.contact_source',string='Source',store=True,readonly=True)
    payment_receipt_amount = fields.Float(string='Payment Receipt',compute='_compute_payment_receipt_amount',readonly=True)
    payment_receipt_date = fields.Date(string='Payment Receipt Date',compute='_compute_payment_receipt_amount',readonly=True)
    balance_due = fields.Monetary(string='Balance Due',compute='_compute_balance_due',readonly=True,currency_field='currency_id')
    is_last = fields.Boolean(string="Is Last", compute="_compute_is_last", search="_search_is_last")
    gross_value_aed = fields.Monetary(
        string='Gross Value',
        currency_field='aed_currency_id',
        compute='_compute_gross_value_aed',
        store=True,
        readonly=True
    )

    @api.depends('sub_total_aed', 'total_cost_aed')
    def _compute_gross_value_aed(self):
        for record in self:
            record.gross_value_aed = record.sub_total_aed - record.total_cost_aed

    @api.depends_context('uid')
    def _compute_is_admin(self):
        is_user_admin = self.env.user.has_group('base.group_erp_manager')
        for record in self:
            record.is_admin = is_user_admin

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

    def _compute_is_last(self):
        for rec in self:
            rec.is_last = False

    @api.depends('expected_delivery_date', 'line_ids.expected_delivery_date')
    def _compute_expected_delivery_all(self):
        for rec in self:
            if rec.expected_delivery_date and rec.expected_delivery_date != 'custom':
                selection_dict = dict(rec._fields['expected_delivery_date'].selection)
                rec.expected_delivery_all = selection_dict.get(rec.expected_delivery_date, '')
            else:
                # If 'custom' is selected, check if all lines have the same date
                dates = rec.line_ids.mapped('expected_delivery_date')
                if dates and all(dates) and len(set(dates)) == 1:
                    date_key = dates[0]
                    selection_dict = dict(self.env['invoice.management.line']._fields['expected_delivery_date'].selection)
                    rec.expected_delivery_all = selection_dict.get(date_key, '')
                else:
                    rec.expected_delivery_all = False

    def _search_is_last(self, operator, value):
        if operator != '=' or not value:
            return []
        self.env.cr.execute("""
            SELECT MAX(id) 
            FROM invoice_management 
            GROUP BY lead_id, is_preview
        """)
        ids = [r[0] for r in self.env.cr.fetchall()]
        return [('id', 'in', ids)]

    @api.depends('opportunity_id')
    def _compute_payment_receipt_amount(self):
        """Compute total payment receipt amount for the opportunity."""
        for invoice in self:
            if not invoice.opportunity_id:
                invoice.payment_receipt_amount = 0.0
                invoice.payment_receipt_date = False
                continue

            payment_receipts = self.env['payment.receipt'].search([
                ('opportunity_id', '=', invoice.opportunity_id.id),
                ('state', '=', 'posted')
            ])
            invoice.payment_receipt_amount = sum(receipt.amount for receipt in payment_receipts)
            invoice.payment_receipt_date = payment_receipts[0].date if payment_receipts else False
    @api.depends('total_price', 'payment_receipt_amount')
    def _compute_balance_due(self):
        """Compute balance due after subtracting payment receipts."""
        for invoice in self:
            invoice.balance_due = max(0.0, invoice.total_price - invoice.payment_receipt_amount)

    @api.depends(
        'lead_id',
        'lead_id.partner_id',
        'lead_id.partner_id.commercial_partner_id',
    )
    def _compute_snapshot_partner(self):
        for rec in self:
            lead = rec.lead_id
            partner = lead.partner_id if lead else False
            if partner:
                rec.snapshot_partner_id = partner.commercial_partner_id or partner
            else:
                rec.snapshot_partner_id = False

    @api.depends('user_id', 'lead_id', 'lead_id.user_id', 'create_uid')
    def _compute_salesperson_display_name(self):
        for rec in self:
            # Use sudo for legacy users that may be archived/restricted.
            user = rec.user_id or rec.lead_id.user_id or rec.create_uid
            rec.salesperson_display_name = user.sudo().name if user else ''

    @api.depends('user_id', 'lead_id', 'lead_id.user_id', 'create_uid')
    def _compute_salesperson_display_user_id(self):
        for rec in self:
            user = rec.user_id or rec.lead_id.user_id or rec.create_uid
            rec.salesperson_display_user_id = user.sudo() if user else False

    car_year = fields.Char(related='lead_id.first_car_year',string='Year',readonly=True)
    status = fields.Selection([
        ('draft', 'Draft'),
        ('paid', 'Paid')
    ], string="Status", default='draft')
    
    @api.depends('street', 'street2', 'city', 'state_id', 'zip', 'country_id')
    def _compute_customer_address(self):
        for invoice in self:
            parts = [
                invoice.street,
                invoice.street2,
                invoice.city,
                invoice.state_id.name if invoice.state_id else '',
                invoice.zip,
                invoice.country_id.name if invoice.country_id else ''
            ]
            invoice.customer_address = ', '.join(part for part in parts if part)

    @api.depends(
        'line_ids',
        'line_ids.quantity',
        'line_ids.cost',
        'line_ids.unit_price',
        'line_ids.amount',
        'line_ids.other_charges',
        'lead_id.discount_type',
        'lead_id.discount_percentage',
        'lead_id.opportunity_discount_amount',
        'lead_id.custom_currency',
        'apply_vat_for_usd',
    )
    def _compute_totals(self):
        for invoice in self.with_context(skip_proposal_versioning=True):
            # Preserve historical totals for legacy proposals with missing snapshot lines.
            # These totals are stored (store=True); when line_ids are empty, recomputing would
            # overwrite correct historical values with zeros.
            if not invoice.line_ids:
                continue
            subtotal = sum((line.quantity or 0.0) * (line.unit_price or 0.0) for line in invoice.line_ids)
            amount_total = sum(
                (line.amount if line.amount is not None else ((line.quantity or 0.0) * (line.unit_price or 0.0)))
                for line in invoice.line_ids
            )
            total_cost = sum((line.cost or 0.0) * (line.quantity or 0.0) for line in invoice.line_ids)
            other_charges = sum((line.other_charges or 0.0) for line in invoice.line_ids)

            if invoice.lead_id.discount_type == 'line':
                discount_amount = max(0.0, subtotal - amount_total)
                subtotal_after_discount = max(0.0, amount_total)
            else:
                if invoice.lead_id.discount_type == 'percentage':
                    discount_amount = subtotal * ((invoice.lead_id.discount_percentage or 0.0) / 100.0)
                else:
                    discount_amount = invoice.lead_id.opportunity_discount_amount or 0.0
                discount_amount = max(0.0, min(discount_amount, subtotal))
                subtotal_after_discount = max(0.0, subtotal - discount_amount)

            # Determine if VAT should be applied
            # VAT is applied by default unless currency is USD and apply_vat_for_usd is False
            should_apply_vat = True
            if invoice.lead_id and invoice.lead_id.custom_currency == 'USD' and not invoice.apply_vat_for_usd:
                should_apply_vat = False

            if should_apply_vat:
                vat_amount = subtotal_after_discount * 0.05
                vat_cost = total_cost * 0.05
                cost_after_vat = total_cost + vat_cost
            else:
                vat_amount = 0.0
                vat_cost = 0.0
                cost_after_vat = total_cost

            grand_total = subtotal_after_discount + vat_amount

            invoice.sub_total = subtotal
            invoice.other_charges = other_charges
            invoice.discount_amount = discount_amount
            invoice.sub_total_after_discount = subtotal_after_discount
            invoice.vat_amount = vat_amount
            invoice.vat_price = vat_amount
            invoice.vat_cost = vat_cost
            invoice.cost_after_vat = cost_after_vat
            invoice.total_price = grand_total
            invoice.total_cost = total_cost

    @api.depends('lead_id.custom_currency')
    def _compute_display_currency_id(self):
        """Compute display currency based on opportunity currency"""
        usd_currency = self.env['res.currency'].search([('name', '=', 'USD')], limit=1)
        aed_currency = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for invoice in self:
            if invoice.lead_id and invoice.lead_id.custom_currency == 'USD':
                invoice.display_currency_id = usd_currency.id if usd_currency else invoice.currency_id.id
            else:
                invoice.display_currency_id = aed_currency.id if aed_currency else invoice.currency_id.id

    @api.depends('lead_id.custom_currency', 'lead_id.exchange_rate')
    def _compute_aed_currency_id(self):
        aed_currency = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for invoice in self:
            invoice.aed_currency_id = aed_currency.id if aed_currency else invoice.currency_id.id

    @api.depends(
        'total_cost',
        'vat_cost',
        'cost_after_vat',
        'sub_total',
        'discount_amount',
        'sub_total_after_discount',
        'vat_price',
        'total_price',
        'other_charges',
        'lead_id.custom_currency',
        'lead_id.exchange_rate',
    )
    def _compute_totals_aed(self):
        for invoice in self.with_context(skip_proposal_versioning=True):
            if invoice.lead_id and invoice.lead_id.custom_currency == 'USD' and invoice.lead_id.exchange_rate:
                rate = invoice.lead_id.exchange_rate
            else:
                rate = 1.0

            invoice.total_cost_aed = (invoice.total_cost or 0.0) * rate
            invoice.vat_cost_aed = (invoice.vat_cost or 0.0) * rate
            invoice.cost_after_vat_aed = (invoice.cost_after_vat or 0.0) * rate
            invoice.sub_total_aed = (invoice.sub_total or 0.0) * rate
            invoice.discount_amount_aed = (invoice.discount_amount or 0.0) * rate
            invoice.sub_total_after_discount_aed = (invoice.sub_total_after_discount or 0.0) * rate
            invoice.vat_price_aed = (invoice.vat_price or 0.0) * rate
            invoice.total_price_aed = (invoice.total_price or 0.0) * rate
            invoice.other_charges_aed = (invoice.other_charges or 0.0) * rate
            # Ensure sub_total_after_discount_aed mapped
            invoice.sub_total_after_discount_aed = (invoice.sub_total_after_discount or 0.0) * rate

    @api.model
    def fix_legacy_proposal_lines_and_salesperson(self, limit=0, allow_fill_lines_from_customer_needs=False):
        """
        Fix legacy proposals that were created before line_ids/user_id
        were consistently populated.

        Conditions fixed:
        - user_id is empty
        - line_ids is empty

        IMPORTANT:
        - By default, this method will ONLY restore missing salesperson.
        - Filling proposal lines from current Customer Needs can corrupt historical proposals
          (because the wizard may have selected only a subset). Therefore, line rebuilding
          is opt-in via allow_fill_lines_from_customer_needs=True.
        """
        # Target proposals that should be inspected/rebuilt.
        # We broaden the domain to include records with existing lines,
        # because earlier runs may have rebuilt them with "all needs".
        domain = [('is_preview', '=', False)]
        invs = self.search(domain, limit=limit or None)
        _logger.info("Legacy proposal fix: %s invoice.management records found", len(invs))

        for inv in invs:
            lead = inv.lead_id
            if not lead:
                continue

            updates = {}

            # Salesperson in the form uses user_id directly; legacy records may miss it.
            if not inv.user_id and lead.user_id:
                updates['user_id'] = lead.user_id.id

            if allow_fill_lines_from_customer_needs and not inv.line_ids:
                is_line_discount = lead.discount_type == 'line'
                line_commands = []
                seq = 10

                needs_priced = lead.customer_need_line_ids.filtered(
                    lambda l: bool(l.vendor_company_id) and ((l.price or 0.0) > 0.0 or (l.cost or 0.0) > 0.0)
                )
                for need in needs_priced:
                    # EPC-first, then manual description, then spare name (align wizard).
                    desc = (need.epc or '').strip()
                    if not desc:
                        desc = (need.description or '').strip()
                    if not desc:
                        desc = need.spare_name_id.name if need.spare_name_id else ''

                    part_no = need.reference or need.epc or ''
                    nature = need.get_nature_of_part_display() if hasattr(need, 'get_nature_of_part_display') else ''
                    qty = need.quantity or 0.0
                    cost = need.cost or 0.0
                    unit_price = need.price or 0.0

                    line_amount = (
                        (need.price_after_discount or 0.0)
                        if is_line_discount
                        else (qty * unit_price)
                    )

                    line_commands.append((0, 0, {
                        'sequence': seq,
                        'description': desc,
                        'part_no': part_no,
                        'nature': nature,
                        'quantity': qty,
                        'cost': cost,
                        'other_charges': need.other_charges or 0.0,
                        'unit_price': unit_price,
                        'amount': line_amount,
                    }))
                    seq += 10

                updates['line_ids'] = line_commands

            if updates:
                inv.with_context(skip_proposal_versioning=True).write(updates)

        return True

    @api.model
    def fix_preview_attachment_binding(self):
        """
        Rebind attachments currently linked to transient wizard records
        (crm.proposal.wizard) but referenced by invoice.management.
        This prevents autovacuum FK errors.
        """
        cr = self.env.cr
        cr.execute(
            """
            UPDATE ir_attachment a
               SET res_model = 'crm.lead',
                   res_id = im.lead_id
              FROM invoice_management im
             WHERE im.attachment_id = a.id
               AND a.res_model = 'crm.proposal.wizard'
               AND im.lead_id IS NOT NULL
            """
        )
        _logger.info("Rebound preview attachments from transient model: %s rows", cr.rowcount)
        return True

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            # Keep persisted totals non-null even if not provided by caller.
            vals.setdefault('total_cost', 0.0)
            vals.setdefault('total_price', 0.0)
            vals.setdefault('sub_total', 0.0)
            vals.setdefault('discount_amount', 0.0)
            vals.setdefault('sub_total_after_discount', 0.0)
            vals.setdefault('vat_amount', 0.0)
            vals.setdefault('vat_cost', 0.0)
            vals.setdefault('vat_price', 0.0)
            vals.setdefault('cost_after_vat', 0.0)
            vals.setdefault('other_charges', 0.0)

            if vals.get('is_preview'):
                vals['name'] = _('PREVIEW')
                continue
                
            if 'quotation_number' in vals and vals['quotation_number']:
                base_quotation_number = vals['quotation_number']
                existing_invoices = self.search([
                    ('quotation_number', '=like', base_quotation_number + '%')
                ], order='name desc')

                if existing_invoices:
                    max_suffix = 0
                    for invoice in existing_invoices:
                        invoice_name = (invoice.name or '').replace(' (Edit)', '')
                        if invoice_name == base_quotation_number:
                            max_suffix = max(max_suffix, 0)
                        elif '/' in invoice_name:
                            parts = invoice_name.split('/')
                            if len(parts) == 4:
                                try:
                                    suffix = int(parts[3])
                                    max_suffix = max(max_suffix, suffix)
                                except ValueError:
                                    pass
                    new_suffix = max_suffix + 1
                    vals['name'] = f"{base_quotation_number}/{new_suffix:04d}"
                else:
                    vals['name'] = base_quotation_number
            else:
                if vals.get('name', _('New')) == _('New'):
                    vals['name'] = self.env['ir.sequence'].next_by_code('invoice.management') or _('New')
        return super().create(vals_list)

    def write(self, vals):
        """Version proposal on edits from Proposal form.
        - expected_delivery_date only: keep same record, append '(Edit)' once.
        - any other user change: create a new proposal version.
        """
        # When a proposal is edited, its previously generated PDF attachment becomes stale.
        # Clear the cached attachment so the next download regenerates the PDF.
        if vals and 'attachment_id' not in vals:
            for record in self:
                if record.attachment_id:
                    # Using sudo() to ensure we can clear it regardless of permissions
                    record.sudo().attachment_id = False

        if self.env.context.get('skip_proposal_versioning'):
            return super().write(vals)

        if len(self) != 1:
            return super().write(vals)

        ignored_keys = {'write_date', 'write_uid', '__last_update', 'active'}
        changed_keys = set(vals.keys()) - ignored_keys
        if not changed_keys:
            return super().write(vals)

        only_expected_delivery_changed = changed_keys == {'expected_delivery_date'}
        if only_expected_delivery_changed:
            res = super().write(vals)
            if self.name and not self.name.endswith(' (Edit)'):
                super(InvoiceManagement, self.with_context(skip_proposal_versioning=True)).write({
                    'name': f"{self.name} (Edit)"
                })
            return res

        default_vals = dict(vals)
        default_vals['name'] = _('New')
        
        if 'line_ids' in default_vals:
            final_new_lines = []
            
            current_lines = {line.id: {
                'sequence': line.sequence,
                'description': line.description,
                'part_no': line.part_no,
                'nature': line.nature,
                'quantity': line.quantity,
                'cost': line.cost,
                'other_charges': line.other_charges,
                'unit_price': line.unit_price,
                'amount': line.amount,
            } for line in self.line_ids}
            
            ordered_existing_ids = [line.id for line in self.line_ids]
            
            for cmd in default_vals['line_ids']:
                cmd_type = cmd[0]
                if cmd_type == 0:
                    final_new_lines.append((0, 0, cmd[2]))
                elif cmd_type == 1:
                    if cmd[1] in current_lines:
                        current_lines[cmd[1]].update(cmd[2])
                elif cmd_type in (2, 3):
                    if cmd[1] in current_lines:
                        del current_lines[cmd[1]]
                elif cmd_type == 5:
                    current_lines.clear()
                    ordered_existing_ids.clear()
                elif cmd_type == 6:
                    ordered_existing_ids = [i for i in cmd[2] if i in current_lines]
                    current_lines = {i: current_lines[i] for i in ordered_existing_ids}

            existing_lines_commands = [(0, 0, current_lines[i]) for i in ordered_existing_ids if i in current_lines]
            
            default_vals['line_ids'] = existing_lines_commands + final_new_lines
        else:
            default_vals['line_ids'] = [(0, 0, {
                'sequence': line.sequence,
                'description': line.description,
                'part_no': line.part_no,
                'nature': line.nature,
                'quantity': line.quantity,
                'cost': line.cost,
                'other_charges': line.other_charges,
                'unit_price': line.unit_price,
                'amount': line.amount,
            }) for line in self.line_ids]

        self.with_context(skip_proposal_versioning=True).copy(default=default_vals)
        return True

    def copy(self, default=None):
        """Duplicate proposal with explicit snapshot lines copy.

        Some deployments may not keep One2many lines through the generic copy
        flow, so we enforce line duplication here.
        """
        self.ensure_one()
        default = dict(default or {})

        if 'name' not in default:
            default['name'] = _('New')

        if 'line_ids' not in default:
            default['line_ids'] = [(0, 0, {
                'sequence': line.sequence,
                'description': line.description,
                'part_no': line.part_no,
                'nature': line.nature,
                'quantity': line.quantity,
                'cost': line.cost,
                'other_charges': line.other_charges,
                'unit_price': line.unit_price,
                'amount': line.amount,
            }) for line in self.line_ids]

        return super().copy(default)

    def action_preview_proposal(self):
        self.ensure_one()
        return self._queue_report_generation(is_preview=True)

    def action_download_proposal(self):
        self.ensure_one()
        return self._queue_report_generation(is_preview=False)

    def _queue_report_generation(self, is_preview=False):
        """Queue the report generation in the background or reuse existing attachment."""
        self.ensure_one()
        
        # 1. Try to reuse attachment from current record
        if self.attachment_id:
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{self.attachment_id.id}{"?download=true" if not is_preview else ""}',
                'target': 'new' if is_preview else 'self',
            }

        # 2. Try to find a matching record that already has an attachment
        matching_record = self._find_existing_matching_record(is_preview=is_preview)
        if matching_record and matching_record.attachment_id:
            # Link it to self for future use (optional but good)
            self.with_context(skip_proposal_versioning=True).write({'attachment_id': matching_record.attachment_id.id})
            return {
                'type': 'ir.actions.act_url',
                'url': f'/web/content/{matching_record.attachment_id.id}{"?download=true" if not is_preview else ""}',
                'target': 'new' if is_preview else 'self',
            }

        # 3. Check if a task is already pending or processing for this record
        existing_task = self.env['report.generation.queue'].search([
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('report_name', '=', 'reporting.action_report_invoice_management_proposal'),
            ('status', 'in', ['pending', 'processing'])
        ], limit=1)

        if not existing_task:
            file_name = f"{'PREVIEW_' if is_preview else ''}Proposal_{(self.name or 'Draft').replace('/', '_')}.pdf"
            
            self.env['report.generation.queue'].create({
                'res_model': self._name,
                'res_id': self.id,
                'report_name': 'reporting.action_report_invoice_management_proposal',
                'file_name': file_name,
                'source': self.env.context.get('report_source', 'crm'),
            })
        else:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Already in Queue'),
                    'message': _('This proposal is already being generated. You will be notified when it is ready.'),
                    'type': 'warning',
                    'sticky': False,
                }
            }
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Report Queued'),
                'message': _('Your report is being generated in the background. You will be notified when it is ready.'),
                'type': 'info',
                'sticky': False,
            }
        }

    def _find_existing_matching_record(self, is_preview=True):
        """Search for an existing proposal/preview with the same data as current record."""
        self.ensure_one()
        
        # Search for all records for this opportunity, most recent first
        records = self.search([
            ('lead_id', '=', self.lead_id.id),
            ('is_preview', '=', is_preview),
            ('attachment_id', '!=', False),
            ('id', '!=', self.id) # Don't match self if we already checked self.attachment_id
        ], order='id desc')

        for record in records:
            # Compare header data and totals
            if (record.customer_name == self.customer_name and
                (record.mobile or '') == (self.mobile or '') and
                (record.street or '') == (self.street or '') and
                (record.city or '') == (self.city or '') and
                (record.zip or '') == (self.zip or '') and
                record.state_id.id == (self.state_id.id if self.state_id else False) and
                record.country_id.id == (self.country_id.id if self.country_id else False) and
                record.override_car_id.id == (self.override_car_id.id if self.override_car_id else False) and
                (record.car_brand_name or '') == (self.car_brand_name or '') and
                (record.car_model_name or '') == (self.car_model_name or '') and
                (record.car_chassis or '') == (self.car_chassis or '') and
                record.expected_delivery_date == self.expected_delivery_date and
                record.banking_profile_id.id == (self.banking_profile_id.id if self.banking_profile_id else False) and
                (record.bank_name or '') == (self.bank_name or '') and
                (record.account_holder_name or '') == (self.account_holder_name or '') and
                (record.account_number or '') == (self.account_number or '') and
                record.show_car_brand_column == self.show_car_brand_column and
                record.show_car_model_column == self.show_car_model_column and
                record.show_chassis_column == self.show_chassis_column and
                record.show_reference_column == self.show_reference_column and
                record.show_nature_of_part_column == self.show_nature_of_part_column and
                record.report_title == self.report_title and
                abs(record.sub_total - self.sub_total) < 0.01 and
                abs(record.discount_amount - self.discount_amount) < 0.01 and
                abs(record.total_price - self.total_price) < 0.01 and
                abs(record.total_cost - self.total_cost) < 0.01):
                
                # Compare line count
                if len(record.line_ids) != len(self.line_ids):
                    continue
                
                # Compare each line content
                match = True
                for rec_line, self_line in zip(record.line_ids, self.line_ids):
                    if (rec_line.description != self_line.description or
                        (rec_line.part_no or '') != (self_line.part_no or '') or
                        (rec_line.nature or '') != (self_line.nature or '') or
                        abs(rec_line.quantity - self_line.quantity) > 0.001 or
                        abs(rec_line.unit_price - self_line.unit_price) > 0.01 or
                        abs(rec_line.amount - self_line.amount) > 0.01 or
                        abs(rec_line.cost - self_line.cost) > 0.01 or
                        rec_line.expected_delivery_date != self_line.expected_delivery_date):
                        match = False
                        break
                
                if match:
                    return record
        return False

    def _regenerate_attachment(self):
        """Regenerate proposal PDF from current invoice.management values."""
        self.ensure_one()
        old_attachment = self.attachment_id

        report = self.env.ref('reporting.action_report_invoice_management_proposal')
        pdf_content, _pdf_type = self.env['ir.actions.report']._render_qweb_pdf(report.report_name, self.ids)
        name = f"Proposal_{(self.name or 'Draft').replace('/', '_')}.pdf"
        attachment = self.env['ir.attachment'].create({
            'name': name,
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })
        # Bypass proposal versioning while regenerating the PDF attachment.
        # NOTE: We intentionally keep previous attachments instead of unlinking them
        # to avoid 404 errors when a user opens an older link from browser history
        # or from chatter messages pointing to prior proposal PDFs.
        self.with_context(skip_proposal_versioning=True).write({'attachment_id': attachment.id})
        return attachment

    def action_show_address_details(self):
        self.ensure_one()
        view = self.env.ref('reporting.view_invoice_management_address_form')
        return {
            'name': _('Address Details'),
            'type': 'ir.actions.act_window',
            'res_model': 'invoice.management',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
            'views': [(view.id, 'form')],
            'context': {'show_address_only': True}
        }

    def action_show_car_details(self):
        self.ensure_one()
        view = self.env.ref('reporting.view_invoice_management_address_form' if self._context.get('show_address_only') else 'reporting.view_invoice_management_car_form')
        return {
            'name': _('Address Details') if self._context.get('show_address_only') else _('Car Details'),
            'type': 'ir.actions.act_window',
            'res_model': 'invoice.management',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
            'views': [(view.id, 'form')],
            'context': self._context
        }

    def action_unarchive(self):
        if not self.env.user.has_group('base.group_erp_manager'):
            raise UserError(_("Only administrators can unarchive records."))
        return super().action_unarchive()