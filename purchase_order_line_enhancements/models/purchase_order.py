from odoo import models, fields, api
from odoo.exceptions import ValidationError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    custom_tag_ids = fields.Many2many(
        comodel_name='purchase.order.custom.tag',
        relation='purchase_order_custom_tag_rel',
        column1='purchase_order_id',
        column2='tag_id',
        string='Tags',
        help="Select or create tags for this purchase order."
    )
    incoterm_id = fields.Many2one(
        comodel_name='account.incoterms',
        string='Incoterm',
        domain=[('code', 'in', ['EXW', 'FOB', 'CIF'])],
        help='Standard Incoterm for RFQs. Allowed values are EXW, FOB or CIF.'
    )
    multi_vendor_rfq = fields.Boolean(
        string='Multi-Vendor RFQ',
        help='Use BCC vendor email addresses when sending RFQs.'
    )
    rfq_vendor_emails = fields.Char(
        string='Vendor Email Addresses',
        help='Comma-separated vendor email addresses to include as hidden recipients when sending multi-vendor RFQs.'
    )
    import_freight_cost = fields.Float(
        string='Freight Cost',
        help='Estimated freight cost for this RFQ.'
    )
    import_customs_percentage = fields.Float(
        string='Customs Percentage',
        default=5.0,
        readonly=True,
        help='Customs duty percentage fixed at 5% for landed cost calculations.'
    )
    import_vat_percentage = fields.Float(
        string='VAT Percentage',
        default=5.0,
        readonly=True,
        help='VAT percentage fixed at 5% for landed cost calculations.'
    )
    untaxed_amount_before_vat = fields.Monetary(
        string='Untaxed Amount Before Vat',
        currency_field='currency_id',
        compute='_compute_custom_vat_totals',
        store=True,
        readonly=True,
        help='Base untaxed amount after discounts, taken from order lines total price after discount.'
    )
    vat_amount_5 = fields.Monetary(
        string='VAT 5%',
        currency_field='currency_id',
        compute='_compute_custom_vat_totals',
        store=True,
        readonly=True,
        help='Computed VAT amount at a fixed 5% rate on the untaxed base amount.'
    )
    untaxed_amount_after_vat = fields.Monetary(
        string='Untaxed Amount After Vat',
        currency_field='currency_id',
        compute='_compute_custom_vat_totals',
        store=True,
        readonly=True,
        help='Untaxed amount plus the fixed 5% VAT amount.'
    )
    tax_percentage = fields.Float(
        string='Tax 5%',
        default=5.0,
        help='Editable tax percentage, defaulting to 5%.'
    )
    custom_tax_amount = fields.Monetary(
        string='Tax Amount',
        currency_field='currency_id',
        compute='_compute_custom_vat_totals',
        store=True,
        readonly=True,
        help='Absolute tax amount computed from Untaxed Amount After Vat and `tax_percentage`.'
    )
    total_amount_custom = fields.Monetary(
        string='Total (Custom)',
        currency_field='currency_id',
        compute='_compute_custom_vat_totals',
        store=True,
        readonly=True,
        help='Final total amount after the custom VAT calculation.'
    )
    total_in_company_currency_formatted = fields.Char(
        string='Total in Company Currency',
        compute='_compute_total_in_company_currency_formatted',
        store=False,
        readonly=True,
        help='Final custom total converted and formatted in the company currency.'
    )
    import_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='Import Currency',
        default=lambda self: self.env.ref('base.USD', raise_if_not_found=False) or self.env['res.currency'].search([('name', '=', 'USD')], limit=1),
        help='Currency used to capture import-related cost estimates.'
    )
    import_exchange_rate = fields.Float(
        string='Import Exchange Rate',
        help='Exchange rate for converting import costs into the order currency. If set, treated as multiplier from import currency to order currency.'
    )
    manual_currency_rate = fields.Monetary(
        string='Exchange Rate (AED)',
        currency_field='company_currency_id',
        help='Enter the manual exchange rate from the order currency to the company currency (AED).',
    )
    is_local_supplier = fields.Boolean(
        string='Local Supplier',
        compute='_compute_supplier_location',
        store=False,
        help='Indicates whether the supplier is local to the UAE. Import cost details are hidden for local suppliers.'
    )
    aed_currency_id = fields.Many2one(
        comodel_name='res.currency',
        string='AED Currency',
        compute='_compute_aed_currency',
        store=False,
        help='AED currency used to display final totals in AED.'
    )
    amount_total_aed = fields.Monetary(
        string='Total Amount (AED)',
        currency_field='aed_currency_id',
        compute='_compute_total_in_aed',
        store=False,
        help='Order total converted to AED.'
    )
    landed_cost_total_aed = fields.Monetary(
        string='Landed Cost (AED)',
        currency_field='aed_currency_id',
        compute='_compute_total_in_aed',
        store=False,
        help='Landed cost converted to AED.'
    )
    landed_cost_total = fields.Monetary(
        string='Landed Cost',
        currency_field='currency_id',
        compute='_compute_landed_cost',
        store=False,
        help='Estimated total landed cost for this RFQ (informational).'
    )
    landed_cost_per_unit = fields.Float(
        string='Landed Cost per Unit',
        compute='_compute_landed_cost',
        store=False,
        help='Estimated landed cost divided by total ordered quantity.'
    )

    @api.depends('order_line.price_subtotal', 'order_line.product_qty', 'import_freight_cost',
                 'import_customs_percentage', 'import_vat_percentage', 'import_exchange_rate',
                 'import_currency_id', 'currency_id')
    def _compute_landed_cost(self):
        for order in self:
            base = float(order.amount_untaxed or 0.0)
            total_qty = sum(line.product_qty for line in order.order_line)

            # Convert freight if an exchange rate is provided. Treat import_exchange_rate
            # as multiplier from import currency -> order currency when set.
            freight = float(order.import_freight_cost or 0.0)
            if order.import_exchange_rate:
                try:
                    freight = freight * float(order.import_exchange_rate)
                except Exception:
                    freight = float(order.import_freight_cost or 0.0)

            customs_pct = float(order.import_customs_percentage or 0.0)
            vat_pct = float(order.import_vat_percentage or 0.0)
            customs_amt = base * (customs_pct / 100.0)
            vat_amt = base * (vat_pct / 100.0)

            landed_total = base + freight + customs_amt + vat_amt
            order.landed_cost_total = landed_total
            order.landed_cost_per_unit = (landed_total / total_qty) if total_qty else 0.0

    @api.depends('partner_id.country_id')
    def _compute_supplier_location(self):
        for order in self:
            country_code = order.partner_id.country_id.code if order.partner_id.country_id else False
            order.is_local_supplier = country_code == 'AE'

    @api.depends('currency_id')
    def _compute_aed_currency(self):
        aed = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for order in self:
            order.aed_currency_id = aed.id if aed else order.currency_id.id

    @api.depends('amount_total', 'landed_cost_total', 'currency_id', 'aed_currency_id', 'company_id', 'date_order')
    def _compute_total_in_aed(self):
        aed = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for order in self:
            target_currency = aed or order.currency_id
            date = order.date_order.date() if order.date_order else fields.Date.context_today(order)
            order.amount_total_aed = order.currency_id._convert(order.amount_total, target_currency, order.company_id, date)
            order.landed_cost_total_aed = order.currency_id._convert(order.landed_cost_total, target_currency, order.company_id, date)

    @api.depends('order_line.price_subtotal', 'tax_percentage', 'currency_id', 'currency_id.rate', 'manual_currency_rate', 'company_id', 'company_id.currency_id', 'company_id.currency_id.rate')
    def _compute_custom_vat_totals(self):
        for order in self:
            # Base: sum of line subtotals (already reflects discounts)
            untaxed_base = float(sum(line.price_subtotal for line in order.order_line) or 0.0)
            order.untaxed_amount_before_vat = untaxed_base
            # Fixed VAT 5% applied on the untaxed base
            order.vat_amount_5 = untaxed_base * 0.05
            order.untaxed_amount_after_vat = order.untaxed_amount_before_vat + order.vat_amount_5
            # Custom tax percentage is user-editable (stored as percent like 5.0)
            try:
                pct = float(order.tax_percentage or 0.0) / 100.0
            except Exception:
                pct = 0.0
            order.custom_tax_amount = order.untaxed_amount_after_vat * pct
            # Final total is Untaxed After VAT + Custom Tax Amount
            order.total_amount_custom = order.untaxed_amount_after_vat + order.custom_tax_amount

    @api.depends('total_amount_custom', 'currency_id', 'company_id', 'company_id.currency_id', 'manual_currency_rate')
    def _compute_total_in_company_currency_formatted(self):
        for order in self:
            if order.currency_id and order.company_id.currency_id and order.currency_id != order.company_id.currency_id:
                if order.manual_currency_rate:
                    try:
                        converted_total = float(order.total_amount_custom or 0.0) * float(order.manual_currency_rate or 0.0)
                    except (TypeError, ValueError):
                        converted_total = order.currency_id._convert(
                            order.total_amount_custom,
                            order.company_id.currency_id,
                            order.company_id,
                            fields.Date.context_today(order),
                        )
                else:
                    converted_total = order.currency_id._convert(
                        order.total_amount_custom,
                        order.company_id.currency_id,
                        order.company_id,
                        fields.Date.context_today(order),
                    )
                order.total_in_company_currency_formatted = '({})'.format(
                    order.company_id.currency_id.format(converted_total)
                ) if converted_total else False
            else:
                order.total_in_company_currency_formatted = False

    @api.onchange('tax_percentage', 'order_line', 'manual_currency_rate', 'currency_id')
    def _onchange_custom_vat_totals(self):
        # Provide immediate feedback in the form when tax percentage or currency changes.
        for order in self:
            untaxed_base = float(sum(line.price_subtotal for line in order.order_line) or 0.0)
            order.untaxed_amount_before_vat = untaxed_base
            order.vat_amount_5 = untaxed_base * 0.05
            order.untaxed_amount_after_vat = order.untaxed_amount_before_vat + order.vat_amount_5
            try:
                pct = float(order.tax_percentage or 0.0) / 100.0
            except Exception:
                pct = 0.0
            order.custom_tax_amount = order.untaxed_amount_after_vat * pct
            order.total_amount_custom = order.untaxed_amount_after_vat + order.custom_tax_amount
            if order.currency_id and order.company_id.currency_id and order.currency_id != order.company_id.currency_id:
                converted_total = order.currency_id._convert(
                    order.total_amount_custom,
                    order.company_id.currency_id,
                    order.company_id,
                    fields.Date.context_today(order),
                )
                order.total_in_company_currency_formatted = '({})'.format(
                    order.company_id.currency_id.format(converted_total)
                ) if converted_total else False
            else:
                order.total_in_company_currency_formatted = False

    @api.depends('currency_id', 'date_order', 'company_id', 'manual_currency_rate')
    def _compute_currency_rate(self):
        for order in self:
            if order.currency_id == order.company_id.currency_id:
                order.currency_rate = 1.0
            elif order.manual_currency_rate:
                try:
                    order.currency_rate = 1.0 / float(order.manual_currency_rate)
                except (TypeError, ZeroDivisionError):
                    order.currency_rate = self.env['res.currency']._get_conversion_rate(
                        from_currency=order.company_id.currency_id,
                        to_currency=order.currency_id,
                        company=order.company_id,
                        date=(order.date_order or fields.Datetime.now()).date(),
                    )
            else:
                order.currency_rate = self.env['res.currency']._get_conversion_rate(
                    from_currency=order.company_id.currency_id,
                    to_currency=order.currency_id,
                    company=order.company_id,
                    date=(order.date_order or fields.Datetime.now()).date(),
                )

    @api.onchange('currency_id')
    def _onchange_currency_id_clear_manual_rate(self):
        for order in self:
            order.manual_currency_rate = False

    @api.constrains('incoterm_id', 'state')
    def _check_incoterm_for_rfq(self):
        for order in self:
            if order.state in ('draft', 'sent', 'to approve'):
                if not order.incoterm_id:
                    raise ValidationError(
                        'Incoterm is required on RFQs. Please select EXW, FOB or CIF before saving.'
                    )
                if order.incoterm_id.code not in ('EXW', 'FOB', 'CIF'):
                    raise ValidationError(
                        'Only EXW, FOB or CIF are allowed for RFQs.'
                    )

    def action_rfq_send(self):
        self.ensure_one()
        action = super().action_rfq_send()
        if self.multi_vendor_rfq and self.rfq_vendor_emails:
            action['context'] = dict(action.get('context', {}), default_email_bcc=self.rfq_vendor_emails)
        return action
