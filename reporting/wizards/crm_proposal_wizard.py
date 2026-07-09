import base64
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError

class CrmProposalWizard(models.TransientModel):
    _name = 'crm.proposal.wizard'
    _description = 'CRM Proposal Wizard'

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True)
    terms_id = fields.Many2one(
        'reporting.terms',
        string='Terms & Conditions',
        domain="[('type', '=', 'proposal'), ('active', '=', True)]",
        default=lambda self: self.env['reporting.terms'].search([
            ('type', '=', 'proposal'),
            ('active', '=', True)
        ], limit=1)
    )
    company_currency_id = fields.Many2one(related='lead_id.company_currency',readonly=True,string='Currency')
    # Discount fields are directly linked to the Opportunity to avoid overlap.
    discount_type = fields.Selection(related='lead_id.discount_type',readonly=False,string='Discount Type')
    discount_percentage = fields.Float(related='lead_id.discount_percentage',readonly=False,string='Discount %')
    discount_fixed_amount = fields.Monetary(related='lead_id.discount_fixed_amount',readonly=False,string='Fixed Discount Amount (Total)',currency_field='company_currency_id')
    # Wizard totals (shown in the form footer).
    sub_total = fields.Monetary(string='Subtotal',compute='_compute_wizard_totals', readonly=True,currency_field='company_currency_id')
    discount_amount = fields.Monetary(string='Discount Amount',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
    sub_total_after_discount = fields.Monetary(string='Subtotal After Discount',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
    # Dynamic VAT percentage for price (admin-only)
    vat_price_percentage = fields.Float(
        string='VAT Price %',
        default=5.0,
        #groups='base.group_erp_manager,base.group_system',
        help='VAT percentage applied to the price. Default: 5%',
    )
    # VAT calculation on price (renamed from vat_amount for clarity)
    vat_price = fields.Monetary(
        string='Vat Price',
        compute='_compute_wizard_totals',
        readonly=True,
        currency_field='company_currency_id',
    )
    # Dynamic VAT percentage for cost (admin-only)
    vat_cost_percentage = fields.Float(
        string='VAT Cost %',
        default=5.0,
        #groups='base.group_erp_manager,base.group_system',
        help='VAT percentage applied to the cost. Default: 5%',
    )
    # VAT calculation on cost (new field)
    vat_cost = fields.Monetary(
        string='Vat Cost',
        compute='_compute_wizard_totals',
        readonly=True,
        currency_field='company_currency_id',
        #groups='base.group_erp_manager,base.group_system',
    )
    other_charges = fields.Monetary(
        string='Other Charges',
        compute='_compute_wizard_totals',
        readonly=True,
        currency_field='company_currency_id',
    )
    total_price = fields.Monetary(
        string='Total Price',
        compute='_compute_wizard_totals',
        readonly=True,
        currency_field='company_currency_id',
    )
    payment_receipt_amount = fields.Monetary(
        string='Payment Receipt',
        compute='_compute_payment_receipt_amount',
        readonly=True,
        currency_field='company_currency_id',
    )
    payment_receipt_date = fields.Date(
        string='Payment Receipt Date',
        compute='_compute_payment_receipt_amount',
        readonly=True,
    )
    total_price_after_payment = fields.Monetary(
        string='Total Price After Payment',
        compute='_compute_total_after_payment',
        readonly=True,
        currency_field='company_currency_id',
    )
    show_banking_info = fields.Boolean(string='Show Banking Information', default=False)
    banking_profile_id = fields.Many2one('crm.banking.profile', string='Banking Profile')
    bank_name = fields.Char(string='Bank Name')
    account_holder_name = fields.Char(string='Account Holder Name')
    account_name = fields.Char(string='Account Name')
    account_currency_id = fields.Many2one('res.currency', string='Account Currency')
    iban = fields.Char(string='IBAN')
    bic_swift = fields.Char(string='BIC/SWIFT')
    account_number = fields.Char(string='Account Number')
    routing_code = fields.Char(string='Routing Code')
    show_header_banner = fields.Boolean(string='Show Header with Banner', default=True)
    print_currency = fields.Selection([
        ('USD', 'USD'),
        ('AED', 'AED')
    ], string='Print Currency', default='AED')
    is_usd_opportunity = fields.Boolean(
        string='Opportunity Currency is USD',
        compute='_compute_is_usd_opportunity',
        store=False,
    )
    apply_vat_for_usd = fields.Boolean(
        string='Apply VAT when Currency is USD',
        default=True,
        help='When enabled, VAT will be calculated even when the currency is USD'
    )

    @api.depends('lead_id.custom_currency')
    def _compute_is_usd_opportunity(self):
        for wizard in self:
            wizard.is_usd_opportunity = bool(wizard.lead_id and wizard.lead_id.custom_currency == 'USD')

    @api.onchange('show_banking_info')
    def _onchange_show_banking_info(self):
        if not self.show_banking_info:
            self.banking_profile_id = False
            self.bank_name = False
            self.account_holder_name = False
            self.account_name = False
            self.account_currency_id = False
            self.iban = False
            self.bic_swift = False
            self.account_number = False
            self.routing_code = False

    @api.onchange('lead_id')
    def _onchange_lead_id_for_vat(self):
        """Set apply_vat_for_usd based on lead's custom_currency"""
        if self.lead_id and self.lead_id.custom_currency == 'USD':
            # For USD currency, default to not applying VAT (user can change if needed)
            self.apply_vat_for_usd = False
        else:
            # For AED or other currencies, always apply VAT
            self.apply_vat_for_usd = True

    @api.onchange('banking_profile_id')
    def _onchange_banking_profile_id(self):
        if self.banking_profile_id:
            self.bank_name = self.banking_profile_id.bank_name
            self.account_holder_name = self.banking_profile_id.account_holder_name
            self.account_name = self.banking_profile_id.account_name
            self.account_currency_id = self.banking_profile_id.account_currency_id.id
            self.iban = self.banking_profile_id.iban
            self.bic_swift = self.banking_profile_id.bic_swift
            self.account_number = self.banking_profile_id.account_number
            self.routing_code = self.banking_profile_id.routing_code
        else:
            self.bank_name = False
            self.account_holder_name = False
            self.account_name = False
            self.account_currency_id = False
            self.iban = False
            self.bic_swift = False
            self.account_number = False
            self.routing_code = False
    title = fields.Many2one('res.partner.title', string='Title')
    customer_name = fields.Char(string='Customer Name')
    customer_phone = fields.Char(string='Customer Phone Number', readonly=True)
    street = fields.Char(string='Street')
    city = fields.Char(string='City')
    state_id = fields.Many2one('res.country.state', string='State')
    zip = fields.Char(string='ZIP')
    country_id = fields.Many2one('res.country', string='Country')
    customer_address = fields.Text(string='Customer Address', compute='_compute_customer_address', store=False)
    invoice_date = fields.Datetime(string='Quotation  Date', default=fields.Datetime.now, readonly=True)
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
    ], string='Expected Delivery', required=False)
    expected_delivery_all = fields.Char(
        string='Expected Delivery (All)',
        compute='_compute_expected_delivery_all',
    )
    quotation_number = fields.Char(string='Quotation Number', compute='_compute_quotation_number', store=False)
    report_title = fields.Selection([
        ('quotation', 'Quotation'),
        ('proforma', 'Proforma Invoice'),
    ], string='Report Title', default='quotation', required=True)

    available_car_ids = fields.Many2many('customer.car', compute='_compute_available_car_ids')
    override_car_id = fields.Many2one('customer.car', string='Car to Display')

    @api.depends('selected_line_ids', 'selected_line_ids.car_id')
    def _compute_available_car_ids(self):
        for wizard in self:
            wizard.available_car_ids = wizard.selected_line_ids.mapped('car_id').filtered(lambda c: c)

    @api.model_create_multi
    #def create(self, vals):
     #   record = super(CrmProposalWizard, self).create(vals)
      #  if 'selected_line_ids' in vals and 'expected_delivery_date' not in vals:
       #     record._sync_expected_delivery_from_lines()
        #return record
    def create(self, vals_list):
        records = super(CrmProposalWizard, self).create(vals_list)
        for record, vals in zip(records, vals_list):
            if 'selected_line_ids' in vals and 'expected_delivery_date' not in vals:
                record._sync_expected_delivery_from_lines()
        return records        

    @api.depends('expected_delivery_date')
    def _compute_expected_delivery_all(self):
        for rec in self:
            if rec.expected_delivery_date and rec.expected_delivery_date != 'custom':
                selection_dict = dict(rec._fields['expected_delivery_date'].selection)
                rec.expected_delivery_all = selection_dict.get(rec.expected_delivery_date, '')
            else:
                rec.expected_delivery_all = False
    show_car_details = fields.Boolean(string='Show Car Details', compute='_compute_show_car_details', store=False)
    car_brand_name = fields.Char(string='Car Brand', compute='_compute_car_info', store=False)
    car_brand_logo = fields.Image(string='Car Brand Logo', compute='_compute_car_info', store=False)
    car_model_name = fields.Char(string='Car Model', compute='_compute_car_info', store=False)
    car_chassis = fields.Char(string='Chassis', compute='_compute_car_info', store=False)
    selected_line_ids = fields.Many2many(
        'customer.need.line',
        string='Selected Lines',
        help="Select the lines to include in this proposal."
    )
    is_first_proposal = fields.Boolean(string='Is First Proposal', default=False)
    show_reference_column = fields.Boolean(string='Show Reference', default=True)
    show_nature_of_part_column = fields.Boolean(string='Show Nature of Part', default=True)
    show_car_brand_column = fields.Boolean(string='Show Car Brand', default=True)
    show_car_model_column = fields.Boolean(string='Show Car Model', default=True)
    show_chassis_column = fields.Boolean(string='Show Chassis', default=True)
    partner_custom_type = fields.Selection(
        related='lead_id.partner_id.partner_custom_type',
        readonly=True,
        string="Partner Custom Type"
    )
    is_company_type = fields.Boolean(string='Is Company Type', compute='_compute_is_company_type', store=True)
    is_person_type = fields.Boolean(string='Is Person Type', compute='_compute_is_person_type', store=True)

    is_admin = fields.Boolean(
    default=lambda self: self.env.user.has_group('base.group_erp_manager')
)
    partner_id = fields.Many2one(
        'res.partner',
        related='lead_id.partner_id',
        readonly=True,
        string='Customer'
    )


    customer_name_label = fields.Char(string='Customer Name Label', compute='_compute_customer_name_label', store=False)


    """customer_needs_text = fields.Text(string='Customer Needs Text', compute='_compute_customer_needs_text')

    @api.depends('selected_line_ids', 'customer_name', 'quotation_number')
    def _compute_customer_needs_text(self):
        for wizard in self:
            lines = []
            lines.append(f"*Quotation:* {wizard.quotation_number or 'Draft'}")
            lines.append(f"*Customer:* {wizard.customer_name or ''}")
            lines.append("")
            total = 0.0
            for idx, line in enumerate(wizard.selected_line_ids, 1):
                desc = line.epc or line.spare_name_id.name or 'N/A'
                ref = f" ({line._get_reference_string()})" if (line.reference and hasattr(line, '_get_reference_string')) else (f" ({line.reference})" if line.reference else "")
                lines.append(f"{idx}. {desc}{ref}")
                lines.append(f"   Qty: {line.quantity} | Price: {line.price} AED")
                total += (line.quantity * line.price)
            vat = total * 0.05
            grand_total = total + vat
            lines.append("")
            lines.append(f"*Sub Total:* {total:.2f} AED")
            lines.append(f"*VAT (5%):* {vat:.2f} AED")
            lines.append(f"*Grand Total:* {grand_total:.2f} AED")
            wizard.customer_needs_text = "\n".join(lines)"""



    @api.model
    def default_get(self, fields):
        res = super(CrmProposalWizard, self).default_get(fields)
        if self.env.context.get('is_first_proposal'):
            res['is_first_proposal'] = True

        active_id = self.env.context.get('active_id')
        if active_id:
            lead = self.env['crm.lead'].browse(active_id)
            res['lead_id'] = lead.id
            
            partner = lead.partner_id
            res['customer_name'] = partner.name if partner else lead.contact_name
            res['title'] = partner.title.id if partner and partner.title else False
            res['customer_phone'] = lead.mobile or lead.phone
            
            if partner:
                res['street'] = partner.custom_street
                res['city'] = partner.custom_city
                res['state_id'] = partner.custom_state.id if partner.custom_state else False
                res['country_id'] = partner.custom_country.id if partner.custom_country else False
                res['zip'] = partner.zip
            else:
                res['street'] = lead.street
                res['city'] = lead.city
                res['state_id'] = lead.state_id.id if lead.state_id else False
                res['country_id'] = lead.country_id.id if lead.country_id else False
                res['zip'] = lead.zip
            
            res['selected_line_ids'] = [(6, 0, lead.customer_need_line_ids.ids)]
            
            # Default override_car_id if all lines have the same car
            cars = lead.customer_need_line_ids.mapped('car_id').filtered(lambda c: c)
            if cars and all(c == cars[0] for c in cars):
                res['override_car_id'] = cars[0].id
            
            # Sync expected_delivery_date from customer need lines
            deliveries = [d for d in lead.customer_need_line_ids.mapped('expected_delivery_date') if d]
            if deliveries and all(d == deliveries[0] for d in deliveries):
                # All lines have the same expected_delivery_date
                res['expected_delivery_date'] = deliveries[0]
            elif deliveries:
                # Lines have different expected_delivery_dates, set to custom
                res['expected_delivery_date'] = 'custom'
            
            # Default print currency follows lead custom currency when available
            res['print_currency'] = (lead.custom_currency or 'AED') if lead else 'AED'
            res['apply_vat_for_usd'] = False if lead.custom_currency == 'USD' else True
        else:
            res['apply_vat_for_usd'] = True
        res['show_reference_column'] = True
        res['show_nature_of_part_column'] = True
        res['show_car_brand_column'] = True
        res['show_car_model_column'] = True
        res['show_chassis_column'] = True
        return res
    
    @api.onchange('selected_line_ids')
    def _onchange_selected_line_ids(self):
        """Update override_car_id if all selected lines have the same car and sync expected_delivery from lines."""
        if self.selected_line_ids:
            cars = self.selected_line_ids.mapped('car_id').filtered(lambda c: c)
            if cars and all(c == cars[0] for c in cars):
                self.override_car_id = cars[0]
            else:
                self.override_car_id = False
            
            # Sync expected_delivery_date from customer need lines
            self._sync_expected_delivery_from_lines()

    @api.onchange('expected_delivery_date')
    def _onchange_expected_delivery_date(self):
        """Propagate wizard expected delivery selection back to selected customer need lines."""
        if self.expected_delivery_date and self.expected_delivery_date != 'custom' and self.selected_line_ids:
            self.selected_line_ids.write({'expected_delivery_date': self.expected_delivery_date})

    def _sync_expected_delivery_from_lines(self):
        """Helper method to sync expected_delivery_date from selected lines."""
        if not self.selected_line_ids:
            self.expected_delivery_date = False
            return
        
        deliveries = [d for d in self.selected_line_ids.mapped('expected_delivery_date') if d]
        if deliveries and all(d == deliveries[0] for d in deliveries):
            # All lines have the same expected_delivery_date
            self.expected_delivery_date = deliveries[0]
        elif deliveries:
            # Lines have different expected_delivery_dates, set to custom
            self.expected_delivery_date = 'custom'
        else:
            # No expected_delivery_dates in any line
            self.expected_delivery_date = False

    @api.depends('lead_id')
    def _compute_payment_receipt_amount(self):
        """Compute total payment receipt amount for the opportunity."""
        for wizard in self:
            if not wizard.lead_id:
                wizard.payment_receipt_amount = 0.0
                wizard.payment_receipt_date = False
                continue
            
            payment_receipts = self.env['payment.receipt'].search([
                ('opportunity_id', '=', wizard.lead_id.id),
                ('state', '=', 'posted')
            ])
            wizard.payment_receipt_amount = sum(receipt.amount for receipt in payment_receipts)
            wizard.payment_receipt_date = payment_receipts[0].date if payment_receipts else False

    @api.depends('total_price', 'payment_receipt_amount')
    def _compute_total_after_payment(self):
        """Compute balance due after subtracting payment receipts."""
        for wizard in self:
            wizard.total_price_after_payment = max(0.0, wizard.total_price - wizard.payment_receipt_amount)

    def _save_data_to_partner(self):
        """Save address data back to partner if it's provided in the wizard."""
        self.ensure_one()
        partner = self.lead_id.partner_id
        if partner:
            partner_vals = {}
            if self.customer_name and self.customer_name != partner.name:
                partner_vals['name'] = self.customer_name
            if self.street != partner.custom_street:
                partner_vals['custom_street'] = self.street
            if self.city != partner.custom_city:
                partner_vals['custom_city'] = self.city
            if self.state_id != partner.custom_state:
                partner_vals['custom_state'] = self.state_id.id
            if self.country_id != partner.custom_country:
                partner_vals['custom_country'] = self.country_id.id
            if self.zip != partner.zip:
                partner_vals['zip'] = self.zip
            
            if partner_vals:
                partner.write(partner_vals)

    def _validate_uae_state(self):
        """Validate State is filled when Country is UAE - called before generating PDF"""
        self.ensure_one()
        if self.country_id and self.country_id.name == 'United Arab Emirates':
            if not self.state_id:
                raise ValidationError(_('State is required when the country is United Arab Emirates.'))

    def _check_preconditions(self):
        """ Helper method to check if a proposal can be generated. """
        self.ensure_one()
        if not self.selected_line_ids:
            raise UserError(_("You must select at least one customer need line to include in the proposal."))
        
        # Validate UAE State requirement
        self._validate_uae_state()

    def _create_proposal_attachment(self, pdf_content, file_name):
        """Create attachment and link to lead"""
        attachment = self.env['ir.attachment'].create({
            'name': file_name,
            'type': 'binary',
            'datas': base64.b64encode(pdf_content),
            'res_model': 'crm.lead',
            'res_id': self.lead_id.id,
            'mimetype': 'application/pdf'
        })
        
        # Update lead with attachment references
        update_vals = {
            'last_proposal_attachment_id': attachment.id,
            'proposal_generated_count': self.lead_id.proposal_generated_count + 1
        }
        
        if self.is_first_proposal and not self.lead_id.first_proposal_attachment_id:
            update_vals['first_proposal_attachment_id'] = attachment.id
            
        self.lead_id.write(update_vals)
        
        return attachment

    def action_print_proposal(self):
        """ Opens the report in a new browser tab (print view). """
        self._check_preconditions()
        return self.env.ref('reporting.action_report_crm_proposal').report_action(self)

    def action_download_proposal(self):
        """ Forces the browser to download the report as a PDF file. """
        self._save_data_to_partner()
        report_source = self.env.context.get('report_source', 'crm')

        # Create the linked Sales Order only once.
        if not self.lead_id.sale_order_id:
            self.lead_id._create_sale_order_from_opportunity()

        matching_proposal = self._find_existing_matching_record(is_preview=False)
        if matching_proposal:
            if matching_proposal.attachment_id:
                return {
                    'type': 'ir.actions.act_url',
                    'url': f'/web/content/{matching_proposal.attachment_id.id}?download=true',
                    'target': 'self',
                }
            # If matching record exists but no attachment, check queue
            return matching_proposal.with_context(report_source=report_source).action_download_proposal()

        return self._action_generate_proposal(is_preview=False, report_source=report_source)

    '''def action_preview_proposal(self):
        """ Opens the proposal in a new browser tab. """
        self._save_data_to_partner()
        return self._action_generate_proposal(is_preview=True)'''

    def _action_generate_proposal(self, is_preview=False, report_source=None):
        """ Helper method to queue proposal generation. """
        self._check_preconditions()
        report_source = report_source or self.env.context.get('report_source', 'crm')

        if not self.country_id:
            raise UserError(_("Please select a Country before generating the proposal."))

        name_part = self.customer_name or "Customer"
        name_part = name_part.replace(" ", "")
        
        quotation_part = self.quotation_number or "Draft"
        quotation_part_safe = quotation_part.replace("/", "-").replace("\\", "-")
        
        file_name = f"{'PREVIEW_' if is_preview else ''}{name_part}_{quotation_part_safe}.pdf"
        
        # Totals aligned with report_crm_proposal_document (line vs global discount)
        lead = self.lead_id
        is_line_discount = lead.discount_type == 'line'
        amount_untaxed = sum(
            line.price_after_discount if is_line_discount else (line.price * line.quantity)
            for line in self.selected_line_ids
        )
        discount_amount = 0.0 if is_line_discount else (lead.opportunity_discount_amount or 0.0)
        amount_after_discount = max(0.0, amount_untaxed - discount_amount)
        vat_amount = amount_after_discount * 0.05
        total_price_inclusive = amount_after_discount + vat_amount
        total_cost = sum((line.cost or 0.0) * line.quantity for line in self.selected_line_ids)
        total_other_charges = sum((line.other_charges or 0.0) for line in self.selected_line_ids)

        line_commands = []
        seq = 10
        for line in self.selected_line_ids:
            # Proposal description should be EPC-first (business requirement).
            # Fallbacks: manual description, then spare name.
            desc = (line.epc or '').strip()
            if not desc:
                desc = (line.description or '').strip()
            if not desc:
                desc = line.spare_name_id.name if line.spare_name_id else ''
            part_no = line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else line.epc or '')
            nature = line.get_nature_of_part_display()
            qty = line.quantity or 0.0
            cost = line.cost or 0.0
            unit_price = line.price or 0.0
            line_amount = (
                (line.price_after_discount or 0.0)
                if is_line_discount
                else qty * unit_price
            )
            
            # Map expected delivery date: wizard global value overrides unless 'custom' is selected.
            line_delivery = self.expected_delivery_date if self.expected_delivery_date != 'custom' else line.expected_delivery_date

            line_commands.append((0, 0, {
                'sequence': seq,
                'description': desc,
                'part_no': part_no,
                'nature': nature,
                'quantity': qty,
                'cost': cost,
                'other_charges': line.other_charges or 0.0,
                'unit_price': unit_price,
                'amount': line_amount,
                'car_brand_name': line.car_brand_name,
                'car_model_name': line.car_model_name,
                'expected_delivery_date': line_delivery,
            }))
            seq += 10

        invoice_data = {
            'lead_id': lead.id,
            'opportunity_id': lead.id,
            'user_id': lead.user_id.id,
            'customer_name': self.customer_name,
            'title': self.title.id,
            'mobile': self.customer_phone,
            'country_id': self.country_id.id,
            'street': self.street,
            'city': self.city,
            'state_id': self.state_id.id,
            'zip': self.zip,
            'quotation_date': self.invoice_date,
            'expected_delivery_date': self.expected_delivery_date,
            'car_brand_name': self.car_brand_name,
            'car_brand_logo': self.car_brand_logo,
            'override_car_id': self.override_car_id.id,
            'car_model_name': self.car_model_name,
            'car_chassis': self.car_chassis,
            'sub_total': amount_untaxed,
            'discount_amount': discount_amount,
            'sub_total_after_discount': amount_after_discount,
            'vat_amount': vat_amount,
            'total_price': total_price_inclusive,
            'total_cost': total_cost,
            'other_charges': total_other_charges,
            'currency_id': lead.company_currency.id,
            'print_currency': self.print_currency,
            'quotation_number': self.quotation_number,
            'terms_id': self.terms_id.id,
            'report_title': self.report_title,

            'show_reference_column': self.show_reference_column,
            'show_nature_of_part_column': self.show_nature_of_part_column,
            'show_car_brand_column': self.show_car_brand_column,
            'show_car_model_column': self.show_car_model_column,
            'show_chassis_column': self.show_chassis_column,
            'show_header_banner': self.show_header_banner,
            'apply_vat_for_usd': self.apply_vat_for_usd,
            'is_preview': is_preview,
            'line_ids': line_commands,
            'banking_profile_id': self.banking_profile_id.id,
            'bank_name': self.bank_name,
            'account_holder_name': self.account_holder_name,
            'account_name': self.account_name,
            'account_currency_id': self.account_currency_id.id,
            'iban': self.iban,
            'bic_swift': self.bic_swift,
            'account_number': self.account_number,
            'routing_code': self.routing_code,
        }
        
        proposal = self.env['invoice.management'].with_context(report_source=report_source).create(invoice_data)

        if not is_preview:
            self.lead_id.proposal_generated_count += 1
            self.lead_id.message_post(body=_("Proposal generation queued for %s") % self.customer_name)

        # Let the model handle queueing and notifications
        if is_preview:
            return proposal.with_context(report_source=report_source).action_preview_proposal()
        return proposal.with_context(report_source=report_source).action_download_proposal()

    
    def action_redownload_last_proposal(self):
        """Redownload the last generated proposal"""
        self.ensure_one()
        if not self.lead_id.last_proposal_attachment_id:
            raise UserError(_("No previous proposal found to download."))
        
        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{self.lead_id.last_proposal_attachment_id.id}?download=true',
            'target': 'self',
        }

    @api.depends(
        'selected_line_ids',
        'selected_line_ids.price',
        'selected_line_ids.quantity',
        'selected_line_ids.price_after_discount',
        'selected_line_ids.cost',
        'selected_line_ids.other_charges',
        'lead_id.discount_type',
        'lead_id.opportunity_discount_amount',
        'lead_id.custom_currency',
        'apply_vat_for_usd',
        'vat_price_percentage',
        'vat_cost_percentage',
    )
    def _compute_wizard_totals(self):
        """Compute totals to display them in the wizard form."""
        for wizard in self:
            lead = wizard.lead_id
            if not wizard.selected_line_ids or not lead:
                wizard.sub_total = 0.0
                wizard.discount_amount = 0.0
                wizard.sub_total_after_discount = 0.0
                wizard.vat_price = 0.0
                wizard.vat_cost = 0.0
                wizard.other_charges = 0.0
                wizard.total_price = 0.0
                continue

            is_line_discount = lead.discount_type == 'line'

            # Base subtotal BEFORE any discount (sum of qty * unit price).
            base_total = sum(
                (line.price or 0.0) * (line.quantity or 0.0)
                for line in wizard.selected_line_ids
            )

            if is_line_discount:
                # Line-by-line discount: compute the discounted subtotal from price_after_discount.
                discounted_total = sum(
                    (line.price_after_discount or 0.0)
                    for line in wizard.selected_line_ids
                )
                discount_amount = max(0.0, base_total - discounted_total)
                after_discount_subtotal = max(0.0, discounted_total)
            else:
                discount_amount = lead.opportunity_discount_amount or 0.0
                discount_amount = max(0.0, min(discount_amount, base_total))
                after_discount_subtotal = max(0.0, base_total - discount_amount)

            # Calculate total other_charges from lines
            total_other_charges = sum(
                (line.other_charges or 0.0)
                for line in wizard.selected_line_ids
            )

            # Determine if VAT should be applied
            # VAT is applied by default unless currency is USD and apply_vat_for_usd is False
            should_apply_vat = True
            if lead and lead.custom_currency == 'USD' and not wizard.apply_vat_for_usd:
                should_apply_vat = False

            if should_apply_vat:
                # Apply dynamic VAT percentage for price
                vat_price_rate = wizard.vat_price_percentage / 100.0
                vat_price = after_discount_subtotal * vat_price_rate
                
                # Calculate cost if available (assumes lines have a cost field)
                # Multiply cost by quantity for accurate total cost per line
                # If lines don't have cost, vat_cost will be 0
                total_cost = sum(
                    (getattr(line, 'cost', 0.0) or 0.0) * (line.quantity or 0.0)
                    for line in wizard.selected_line_ids
                )
                vat_cost_rate = wizard.vat_cost_percentage / 100.0
                vat_cost = total_cost * vat_cost_rate
            else:
                vat_price = 0.0
                vat_cost = 0.0
            
            grand_total = after_discount_subtotal + vat_price

            # Order expected by the UI:
            # Total before VAT -> Discount -> Total after discount -> VAT Price -> Vat Cost -> Total incl. VAT
            wizard.sub_total = base_total
            wizard.discount_amount = discount_amount
            wizard.sub_total_after_discount = after_discount_subtotal
            wizard.vat_price = vat_price
            wizard.vat_cost = vat_cost
            wizard.other_charges = total_other_charges
            wizard.total_price = grand_total
    
    @api.depends('street', 'city', 'state_id', 'zip', 'country_id')
    def _compute_customer_address(self):
        for wizard in self:
            parts = [
                wizard.country_id.name,
                wizard.zip,   
                wizard.state_id.name, 
                wizard.city,                                            
                wizard.street
            ]
            wizard.customer_address = ', '.join(part for part in parts if part)

    @api.onchange('country_id')
    def _onchange_country_id(self):
        if self.country_id and self.state_id.country_id != self.country_id:
            self.state_id = False

    @api.depends('lead_id', 'invoice_date')
    def _compute_quotation_number(self):
        """Generate quotation number in format: YYYY/MM/OpportunityName"""
        for wizard in self:
            if wizard.lead_id and wizard.invoice_date:
                year = wizard.invoice_date.strftime('%Y')
                month = wizard.invoice_date.strftime('%m')
                opp_name = wizard.lead_id.name or '00001'
                wizard.quotation_number = f"{year}/{month}/{opp_name}"
            else:
                wizard.quotation_number = ''

    @api.depends('selected_line_ids', 'selected_line_ids.car_id')
    def _compute_show_car_details(self):
        """Show car block when at least one line has a car (one car or N/A for multiple)."""
        for wizard in self:
            if not wizard.selected_line_ids:
                wizard.show_car_details = False
                continue
            cars = wizard.selected_line_ids.mapped('car_id').filtered(lambda c: c)
            wizard.show_car_details = bool(cars)

    @api.depends('override_car_id')
    def _compute_car_info(self):
        """Top car info only if override_car_id is set."""
        for wizard in self:
            car = wizard.override_car_id
            if car:
                wizard.car_brand_name = car.brand_id.name if car.brand_id else ''
                wizard.car_brand_logo = car.brand_id.logo if car.brand_id else False
                wizard.car_model_name = car.model_id.name if car.model_id else ''
                wizard.car_chassis = car.vin if car.vin else ''
            else:
                wizard.car_brand_name = ''
                wizard.car_brand_logo = False
                wizard.car_model_name = ''
                wizard.car_chassis = ''
    
    @api.depends('lead_id', 'lead_id.partner_id.partner_custom_type', 'partner_custom_type')
    def _compute_is_company_type(self):
        """Check if partner type is a company type"""
        company_types = ['garage', 'whole_sales', 'company', 'wholesales']
        for wizard in self:
            partner_type = wizard.partner_custom_type
            
            if not partner_type and wizard.lead_id and wizard.lead_id.partner_id:
                partner_type = wizard.lead_id.partner_id.partner_custom_type
            
            wizard.is_company_type = partner_type in company_types
    
    @api.depends('lead_id', 'lead_id.partner_id.partner_custom_type', 'partner_custom_type')
    def _compute_is_person_type(self):
        """Check if partner type is a person type"""
        person_types = ['person', 'freelancer']
        for wizard in self:
            partner_type = wizard.partner_custom_type
            
            if not partner_type and wizard.lead_id and wizard.lead_id.partner_id:
                partner_type = wizard.lead_id.partner_id.partner_custom_type
            
            wizard.is_person_type = partner_type in person_types
    
    @api.depends('is_company_type', 'is_person_type')
    def _compute_customer_name_label(self):
        """Compute the label for customer name field"""
        for wizard in self:
            if wizard.is_company_type:
                wizard.customer_name_label = 'Company Name'
            else:
                wizard.customer_name_label = 'Customer Name'
    
    @api.onchange('lead_id')
    def _onchange_lead_id(self):
        """Recalculate computed fields when lead changes"""
        if self.lead_id:
            self._compute_is_company_type()
            self._compute_is_person_type()


################################################################################
    def _find_existing_matching_record(self, is_preview=True):
        """Search for an existing proposal/preview with the same data as wizard."""
        self.ensure_one()
        
        # Calculate expected totals to match against stored records
        lead = self.lead_id
        is_line_discount = lead.discount_type == 'line'
        
        expected_sub_total = sum(
            (line.price or 0.0) * (line.quantity or 0.0)
            for line in self.selected_line_ids
        )
        
        if is_line_discount:
            expected_untaxed = sum(line.price_after_discount for line in self.selected_line_ids)
            expected_discount = max(0.0, expected_sub_total - expected_untaxed)
        else:
            expected_discount = lead.opportunity_discount_amount or 0.0
            expected_untaxed = max(0.0, expected_sub_total - expected_discount)
            
        expected_vat = expected_untaxed * 0.05
        expected_total = expected_untaxed + expected_vat
        expected_total_cost = sum((line.cost or 0.0) * line.quantity for line in self.selected_line_ids)
        expected_other_charges = sum((line.other_charges or 0.0) for line in self.selected_line_ids)

        # Search for all records for this opportunity, most recent first
        records = self.env['invoice.management'].search([
            ('lead_id', '=', self.lead_id.id),
            ('is_preview', '=', is_preview),
        ], order='id desc')

        for record in records:
            # Compare header data and totals
            if (record.customer_name == self.customer_name and
                record.terms_id.id == self.terms_id.id and
                record.banking_profile_id.id == (self.banking_profile_id.id if self.banking_profile_id else False) and
                (record.mobile or '') == (self.customer_phone or '') and
                (record.bank_name or '') == (self.bank_name or '') and
                (record.account_holder_name or '') == (self.account_holder_name or '') and
                (record.account_name or '') == (self.account_name or '') and
                record.account_currency_id.id == (self.account_currency_id.id if self.account_currency_id else False) and
                (record.iban or '') == (self.iban or '') and
                (record.bic_swift or '') == (self.bic_swift or '') and
                (record.account_number or '') == (self.account_number or '') and
                (record.routing_code or '') == (self.routing_code or '') and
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
                record.show_car_brand_column == self.show_car_brand_column and
                record.show_car_model_column == self.show_car_model_column and
                record.show_chassis_column == self.show_chassis_column and
                record.show_reference_column == self.show_reference_column and
                record.show_nature_of_part_column == self.show_nature_of_part_column and
                record.report_title == self.report_title and
                abs(record.sub_total - expected_sub_total) < 0.01 and
                abs(record.discount_amount - expected_discount) < 0.01 and
                abs(record.total_price - expected_total) < 0.01 and
                abs(record.total_cost - expected_total_cost) < 0.01 and
                abs((record.other_charges or 0.0) - expected_other_charges) < 0.01):
                
                # Compare line count
                if len(record.line_ids) != len(self.selected_line_ids):
                    continue
                
                # Compare each line content
                match = True
                for inv_line, wizard_line in zip(record.line_ids, self.selected_line_ids):
                    # Description logic must match _action_generate_proposal
                    wizard_desc = (wizard_line.epc or '').strip()
                    if not wizard_desc:
                        wizard_desc = (wizard_line.description or '').strip()
                    if not wizard_desc:
                        wizard_desc = wizard_line.spare_name_id.name if wizard_line.spare_name_id else ''
                    
                    wizard_part_no = wizard_line._get_reference_string() if hasattr(wizard_line, '_get_reference_string') else (wizard_line.reference.display_name if wizard_line.reference else wizard_line.epc or '')
                    wizard_nature = wizard_line.get_nature_of_part_display()
                    
                    wizard_amount = (
                        (wizard_line.price_after_discount or 0.0)
                        if is_line_discount
                        else (wizard_line.quantity * wizard_line.price)
                    )
                    
                    wizard_line_delivery = self.expected_delivery_date if self.expected_delivery_date != 'custom' else wizard_line.expected_delivery_date

                    if (inv_line.description != wizard_desc or
                        (str(inv_line.part_no) if inv_line.part_no else '') != (wizard_part_no or '') or
                        (inv_line.nature or '') != wizard_nature or
                        abs((inv_line.quantity or 0.0) - (wizard_line.quantity or 0.0)) > 0.001 or
                        abs((inv_line.unit_price or 0.0) - (wizard_line.price or 0.0)) > 0.01 or
                        abs((inv_line.amount or 0.0) - (wizard_amount or 0.0)) > 0.01 or
                        abs((inv_line.cost or 0.0) - (wizard_line.cost or 0.0)) > 0.01 or
                        inv_line.expected_delivery_date != wizard_line_delivery):
                        match = False
                        break
                
                if match:
                    return record
        return False


    def action_preview_proposal(self):
        self._save_data_to_partner()

        matching_proposal = self._find_existing_matching_record(is_preview=True)
        if matching_proposal:
            if matching_proposal.attachment_id:
                attachment_id = matching_proposal.attachment_id.id
                return {
                    'type': 'ir.actions.act_url',
                    'url': f'/web/content/{attachment_id}',
                    'target': 'new',
                }
            # If matching record exists but no attachment, check queue
            return matching_proposal.action_preview_proposal()
        return self._action_generate_proposal(is_preview=True)