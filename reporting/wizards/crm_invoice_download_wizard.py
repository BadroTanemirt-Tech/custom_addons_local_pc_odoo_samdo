# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class CrmInvoiceDownloadWizard(models.TransientModel):
    _name = 'crm.invoice.download.wizard'
    _description = 'Invoice Download Wizard'

    def _auto_init(self):
        # Handle field type change from Selection (varchar) to Many2one (int)
        self.env.cr.execute("""
            SELECT data_type 
            FROM information_schema.columns 
            WHERE table_name = 'crm_invoice_download_wizard' AND column_name = 'courier_partner'
        """)
        res = self.env.cr.fetchone()
        if res and res[0] == 'character varying':
            # Rename the old column to avoid conversion error
            self.env.cr.execute("ALTER TABLE crm_invoice_download_wizard RENAME COLUMN courier_partner TO courier_partner_legacy")
        return super()._auto_init()

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True)
    terms_id = fields.Many2one(
        'reporting.terms',
        string='Terms & Conditions',
        domain="[('type', '=', 'invoice'), ('active', '=', True)]",
        default=lambda self: self.env['reporting.terms'].search([
            ('type', '=', 'invoice'),
            ('active', '=', True)
        ], limit=1)
    )
    company_currency_id = fields.Many2one(related='lead_id.company_currency',readonly=True,string='Currency')
    # Discount fields are directly linked to the Opportunity to avoid overlap.
    discount_type = fields.Selection(related='lead_id.discount_type',readonly=False,string='Discount Type')
    discount_percentage = fields.Float(related='lead_id.discount_percentage',readonly=False,string='Discount %')
    discount_fixed_amount = fields.Monetary(related='lead_id.discount_fixed_amount',readonly=False,string='Fixed Discount Amount (Total)',currency_field='company_currency_id')
    # Wizard totals (shown in the form footer).
    sub_total = fields.Monetary(string='Subtotal',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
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
    vat_price = fields.Monetary(string='Vat Price',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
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
    other_charges = fields.Monetary(string='Other Charges',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
    total_price = fields.Monetary(string='Total Price',compute='_compute_wizard_totals',readonly=True,currency_field='company_currency_id')
    payment_receipt_amount = fields.Monetary(string='Payment Receipt',compute='_compute_payment_receipt_amount',readonly=True,currency_field='company_currency_id')
    total_price_after_payment = fields.Monetary(string='Balance Due',compute='_compute_total_after_payment',readonly=True,currency_field='company_currency_id')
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

    @api.depends('lead_id.custom_currency')
    def _compute_is_usd_opportunity(self):
        for wizard in self:
            wizard.is_usd_opportunity = bool(wizard.lead_id and wizard.lead_id.custom_currency == 'USD')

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

    available_car_ids = fields.Many2many('customer.car', compute='_compute_available_car_ids')
    override_car_id = fields.Many2one('customer.car', string='Car to Display')

    @api.depends('selected_line_ids', 'selected_line_ids.car_id')
    def _compute_available_car_ids(self):
        for wizard in self:
            wizard.available_car_ids = wizard.selected_line_ids.mapped('car_id').filtered(lambda c: c)
    
    customer_name = fields.Char(string='Customer Name')
    title = fields.Many2one('res.partner.title', string='Title')
    customer_phone = fields.Char(string='Customer Phone Number')
    trn = fields.Char(string='TRN')
    
    street = fields.Char(string='Street')
    city = fields.Char(string='City')
    state_id = fields.Many2one('res.country.state', string='State')
    zip = fields.Char(string='ZIP')
    country_id = fields.Many2one('res.country', string='Country')
    customer_address = fields.Text(string='Customer Address', compute='_compute_customer_address', store=False)
    
    invoice_date = fields.Datetime(string='Invoice Date', default=fields.Datetime.now)
    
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
    ], string='Expected Delivery', required=True, default='in_stock')
    
    expected_delivery_all = fields.Char(string='Expected Delivery (All)',compute='_compute_expected_delivery_all')
    show_car_details = fields.Boolean(string='Show Car Details', compute='_compute_show_car_details', store=False)
    car_brand_name = fields.Char(string='Car Brand', compute='_compute_car_info', store=False)
    car_brand_logo = fields.Image(string='Car Brand Logo', compute='_compute_car_info', store=False)
    car_model_name = fields.Char(string='Car Model', compute='_compute_car_info', store=False)
    car_chassis = fields.Char(string='Chassis', compute='_compute_car_info', store=False)
    show_reference_column = fields.Boolean(string='Show Reference', default=True)
    show_nature_of_part_column = fields.Boolean(string='Show Nature of Part', default=True)
    show_car_brand_column = fields.Boolean(string='Show Car Brand', default=True)
    show_car_model_column = fields.Boolean(string='Show Car Model', default=True)
    show_chassis_column = fields.Boolean(string='Show Chassis', default=True)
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
    partner_custom_type = fields.Selection(related='lead_id.partner_id.partner_custom_type',readonly=True,string="Partner Custom Type")
    is_company_type = fields.Boolean(string='Is Company Type', compute='_compute_is_company_type', store=True)
    is_person_type = fields.Boolean(string='Is Person Type', compute='_compute_is_person_type', store=True)
    is_admin = fields.Boolean(default=lambda self: self.env.user.has_group('base.group_erp_manager'))
    selected_line_ids = fields.Many2many('customer.need.line',string='Selected Lines',help="Select the lines to include in this invoice.")
    payment_type = fields.Selection([
        ('mix', 'Mixed'),
        ('bank_transfer', 'Bank Transfer'),
        ('cheque', 'Cheque'),
        ('card', 'Card'),
        ('link_payment', 'Link Payment'),
        ('cash', 'Cash'),
        ('cash_on_delivery', 'Cash on Delivery')
    ], string="Payment Type", required=True, default='mix')

    cod_payment_method = fields.Selection([
        ('collected_by_delivery', 'Amount Collected by Our Delivery Person'),
        ('direct_payment_shop', 'Direct Customer Payment')
    ], string="COD Payment Method", default='collected_by_delivery', required=True)

    #payment_terms = fields.Selection([
     #   ('0_payed', 'Pay at Delivery (100%)'),
      #  ('50_payed', '50% Advance Payment Balance with Delivery'),
       # ('75_payed', '75% Advance Payment Balance with Delivery'),
        #('100_payed', '100% Advance Payment Balance with Delivery'),
    #], string='Payment Terms', default='0_payed', required=True)

    payment_cash = fields.Monetary(string='Cash Amount', currency_field='company_currency_id', default=0.0)
    payment_card = fields.Monetary(string='Card Amount', currency_field='company_currency_id', default=0.0)
    payment_bank_transfer = fields.Monetary(string='Bank Transfer Amount', currency_field='company_currency_id', default=0.0)
    payment_link = fields.Monetary(string='Link Payment Amount', currency_field='company_currency_id', default=0.0)
    payment_cod = fields.Monetary(string='Cash on Delivery Amount', currency_field='company_currency_id', default=0.0)
    payment_cheque = fields.Monetary(string='Cheque Amount', currency_field='company_currency_id', default=0.0)
    courier_charges = fields.Monetary(string='Courier Charges',currency_field='company_currency_id',default=0.0)
    delivery_type = fields.Selection([
        ('courier', 'Delivery through Courier by Us'),
        ('customer_paid_courier', 'Customer Paid Courier'),
        ('self_pickup', 'Pickup from Shop by Customer'),
        ('free_delivery', 'Delivery from Us - Free Delivery'),
    ], string='Delivery Type', default='free_delivery', required=True)

    delivering_user = fields.Many2one(
        'res.users', 
        string='Delivering User',
        domain=[('share', '=', False)],
        help="Select the sales person responsible for delivering the order. Only applicable if 'Delivery from Us - Free Delivery' is selected.",
    )

    courier_partner = fields.Many2one('crm.courier.partner', string='Courier Partner', default=lambda self: self.env.ref('reporting.courier_dubai', raise_if_not_found=False),required=True)
    #free_delivery = fields.Boolean(string='Free Delivery', default=False)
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
                    _("Courier Charges must be greater than 0 when selecting Delivery through Courier.")
                )
            
    @api.onchange('payment_type', 'total_price')
    def _onchange_payment_type_mix(self):
        if self.payment_type == 'mix':
            self.payment_cash = self.total_price_after_payment
            self.payment_card = 0.0
            self.payment_bank_transfer = 0.0
            self.payment_link = 0.0
            self.payment_cod = 0.0

    def _get_payment_mismatch_notification(self):
        if self.payment_type == 'mix':
            total_payment = self.payment_cash + self.payment_card + self.payment_bank_transfer + self.payment_link + self.payment_cod + self.payment_cheque
            if abs(total_payment - self.total_price_after_payment) > 0.01:
                return {
                    'type': 'ir.actions.client',
                    'tag': 'display_notification',
                    'params': {
                        'title': _('Payment Amount Mismatch'),
                        'message': _("The sum of mixed payments (%.2f) must be equal to the price due (%.2f).") % (total_payment, self.total_price_after_payment),
                        'type': 'danger',
                        'sticky': False,
                    }
                }
        return False

    product_name_display = fields.Selection(
            [('epc', 'EPC'), ('spare_name', 'Spare Parts Name')],
            string='Product Name Display',
            default='spare_name',
            required=True
        )

    def _default_delivering_user(self):
        return self.env['res.users'].search(
            [('login', '=', 'nisar@samdo.ae')],
            limit=1
        ).id

    @api.model
    def default_get(self, fields_list):
        res = super(CrmInvoiceDownloadWizard, self).default_get(fields_list)
        active_id = self.env.context.get('active_id')
        if active_id:
            lead = self.env['crm.lead'].browse(active_id)
            res['lead_id'] = lead.id
            
            partner = lead.partner_id
            res['customer_name'] = partner.name if partner else lead.contact_name
            res['title'] = partner.title.id if partner and partner.title else False
            res['customer_phone'] = lead.mobile or lead.phone
            res['trn'] = partner.trn if partner else ''
            res['delivering_user'] = self._default_delivering_user() if self._default_delivering_user() else lead.user_id.id if lead.user_id else False
            
            if partner:
                res['street'] = partner.custom_street
                res['city'] = partner.custom_city
                res['state_id'] = partner.custom_state.id if partner.custom_state else False
                res['country_id'] = partner.custom_country.id if partner.custom_country else False
                res['zip'] = partner.zip
                
                if partner.contact_source and partner.contact_source.name == 'SHOP VISIT':
                    res['delivery_type'] = 'free_delivery'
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

            res['show_reference_column'] = True
            res['show_nature_of_part_column'] = True
            res['show_car_brand_column'] = True
            res['show_car_model_column'] = True
            res['show_chassis_column'] = True
            res['apply_vat_for_usd'] = False if lead.custom_currency == 'USD' else True
            # Default print currency follows lead custom currency when available
            res['print_currency'] = (lead.custom_currency or 'AED') if lead else 'AED'

        return res

    @api.onchange('selected_line_ids')
    def _onchange_selected_line_ids(self):
        """Update override_car_id if all selected lines have the same car."""
        if self.selected_line_ids:
            cars = self.selected_line_ids.mapped('car_id').filtered(lambda c: c)
            if cars and all(c == cars[0] for c in cars):
                self.override_car_id = cars[0]
            else:
                self.override_car_id = False

    # --- Computes ---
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

    @api.depends('expected_delivery_date')
    def _compute_expected_delivery_all(self):
        for rec in self:
            if rec.expected_delivery_date and rec.expected_delivery_date != 'custom':
                selection_dict = dict(rec._fields['expected_delivery_date'].selection)
                rec.expected_delivery_all = selection_dict.get(rec.expected_delivery_date, '')
            else:
                rec.expected_delivery_all = False

    @api.depends('selected_line_ids', 'selected_line_ids.car_id')
    def _compute_show_car_details(self):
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

    @api.depends(
        'selected_line_ids',
        'selected_line_ids.price',
        'selected_line_ids.quantity',
        'selected_line_ids.price_after_discount',
        'selected_line_ids.cost',
        'selected_line_ids.other_charges',
        'lead_id.discount_type',
        'lead_id.discount_percentage',
        'lead_id.discount_fixed_amount',
        'lead_id.custom_currency',
        'apply_vat_for_usd',
        'vat_price_percentage',
        'vat_cost_percentage',
        'courier_charges',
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

            # Base subtotal BEFORE any discount (without other_charges)
            base_total = sum(
                (line.price or 0.0) * (line.quantity or 0.0)
                for line in wizard.selected_line_ids
            )

            if is_line_discount:
                discounted_total = sum(
                    (line.price_after_discount or 0.0)
                    for line in wizard.selected_line_ids
                )
                discount_amount = max(0.0, base_total - discounted_total)
                after_discount_subtotal = max(0.0, discounted_total)
            else:
                discount_amount = 0.0
                if lead.discount_type == 'percentage':
                    discount_amount = base_total * (lead.discount_percentage or 0.0) / 100.0
                elif lead.discount_type == 'fixed':
                    discount_amount = min(lead.discount_fixed_amount or 0.0, base_total)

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
            
            grand_total = after_discount_subtotal + vat_price + wizard.courier_charges

            # Order expected by the UI:
            # Total before VAT -> Discount -> Total after discount -> VAT Price -> Vat Cost -> Other Charges -> Total incl. VAT
            wizard.sub_total = base_total
            wizard.discount_amount = discount_amount
            wizard.sub_total_after_discount = after_discount_subtotal
            wizard.vat_price = vat_price
            wizard.vat_cost = vat_cost
            wizard.other_charges = total_other_charges
            wizard.total_price = grand_total

    @api.depends('lead_id')
    def _compute_payment_receipt_amount(self):
        """Compute total payment receipt amount for the opportunity."""
        for wizard in self:
            if not wizard.lead_id:
                wizard.payment_receipt_amount = 0.0
                continue
            
            payment_receipts = self.env['payment.receipt'].search([
                ('opportunity_id', '=', wizard.lead_id.id),
                ('state', '=', 'posted')
            ])
            wizard.payment_receipt_amount = sum(receipt.amount for receipt in payment_receipts)

    @api.depends('total_price', 'payment_receipt_amount')
    def _compute_total_after_payment(self):
        """Compute balance due after subtracting payment receipts."""
        for wizard in self:
            wizard.total_price_after_payment = max(0.0, wizard.total_price - wizard.payment_receipt_amount)

    @api.depends('lead_id', 'lead_id.partner_id.partner_custom_type', 'partner_custom_type')
    def _compute_is_company_type(self):
        company_types = ['garage', 'whole_sales', 'company', 'wholesales']
        for wizard in self:
            partner_type = wizard.partner_custom_type
            if not partner_type and wizard.lead_id and wizard.lead_id.partner_id:
                partner_type = wizard.lead_id.partner_id.partner_custom_type
            wizard.is_company_type = partner_type in company_types
            
    @api.depends('lead_id', 'lead_id.partner_id.partner_custom_type', 'partner_custom_type')
    def _compute_is_person_type(self):
        person_types = ['person', 'freelancer']
        for wizard in self:
            partner_type = wizard.partner_custom_type
            if not partner_type and wizard.lead_id and wizard.lead_id.partner_id:
                partner_type = wizard.lead_id.partner_id.partner_custom_type
            wizard.is_person_type = partner_type in person_types

    @api.onchange('lead_id')
    def _onchange_lead_id(self):
        if self.lead_id:
            self._compute_is_company_type()
            self._compute_is_person_type()

    def action_download_invoice(self):
        notification = self._get_payment_mismatch_notification()
        if notification:
            return notification

        self._save_data_to_partner()
        report_source = self.env.context.get('report_source', 'crm')

        # Trigger Sales Order confirmation and mark the opportunity as Won.
        if self.lead_id.sale_order_id and self.lead_id.sale_order_id.state in ('draft', 'sent'):
            self.lead_id.sale_order_id.with_context(
                skip_opportunity_win=True
            ).action_confirm()

        if not self.lead_id._is_won_stage():
            self.lead_id.action_set_won()

        matching_invoice = self._find_existing_matching_record(is_preview=False)
        if matching_invoice:
            if matching_invoice.attachment_id:
                return {
                    'type': 'ir.actions.act_url',
                    'url': f'/web/content/{matching_invoice.attachment_id.id}?download=true',
                    'target': 'self',
                }
            # If matching record exists but no attachment, check queue
            return matching_invoice.with_context(report_source=report_source).action_download_invoice()

        temp_invoice = self._create_invoice_record(is_preview=False, report_source=report_source)
        return temp_invoice.with_context(report_source=report_source).action_download_invoice()

    def action_preview_invoice(self):
        notification = self._get_payment_mismatch_notification()
        if notification:
            return notification
        self._save_data_to_partner()
        report_source = self.env.context.get('report_source', 'crm')
        
        matching_invoice = self._find_existing_matching_record(is_preview=True)
        if matching_invoice:
            if matching_invoice.attachment_id:
                return {
                    'type': 'ir.actions.act_url',
                    'url': f'/web/content/{matching_invoice.attachment_id.id}',
                    'target': 'new',
                }
            # If matching record exists but no attachment, check queue
            return matching_invoice.with_context(report_source=report_source).action_preview_invoice()
        
        temp_invoice = self._create_invoice_record(is_preview=True, report_source=report_source)
        return temp_invoice.with_context(report_source=report_source).action_preview_invoice()

    def _save_data_to_partner(self):
        """Save TRN and address data back to partner if it's provided in the wizard."""
        self.ensure_one()
        partner = self.lead_id.partner_id
        if partner:
            partner_vals = {}
            if self.customer_name and self.customer_name != partner.name:
                partner_vals['name'] = self.customer_name
            if self.trn and self.trn != partner.trn:
                partner_vals['trn'] = self.trn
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
            raise UserError(_("You must select at least one customer need line to include in the Invoice."))
        
        # Validate UAE State requirement
        self._validate_uae_state()


    def _create_invoice_record(self, is_preview=False, report_source=None):
        self.ensure_one()
        report_source = report_source or self.env.context.get('report_source', 'crm')
        
        if self.country_id.name == 'United Arab Emirates' and not self.state_id:
             raise UserError(_("State is required for United Arab Emirates."))

        if not is_preview and not self.lead_id.base_invoice_number:
            new_seq = self.env['ir.sequence'].next_by_code('crm.temporary.invoice') or _('New')
            self.lead_id.base_invoice_number = new_seq
        
        base_name = self.lead_id.base_invoice_number or _('DRAFT')
        final_name = base_name

        if not is_preview:
            existing_invoices = self.env['crm.temporary.invoice'].search([
                ('name', '=like', base_name + '%')
            ])

            if existing_invoices:
                max_suffix = 0
                has_existing = False
                
                for inv in existing_invoices:
                    if inv.name == base_name:
                        has_existing = True
                        continue
                    
                    if inv.name.startswith(base_name + '/'):
                        try:
                            suffix_part = inv.name[len(base_name)+1:]
                            suffix = int(suffix_part)
                            if suffix > max_suffix:
                                max_suffix = suffix
                        except ValueError:
                            continue
                
                if has_existing or max_suffix > 0:
                    next_suffix = max_suffix + 1
                    final_name = f"{base_name}/{next_suffix:03d}"
        else:
            final_name = _("PREVIEW")

        final_attachment_name = f"Invoice_{final_name.replace('/', '_')}.pdf"

        # === التعديل الأول: الدالة المساعدة لمعالجة الاسم ===
        def get_line_desc(line):
            s_name = (line.spare_name_id.name if line.spare_name_id else '') or (line.spare_name or '')
            epc_val = line.epc or ''
            ref = line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else '')
            if self.product_name_display == 'epc':
                return epc_val or s_name or ref or '-'
            return s_name or epc_val or ref or '-'

        temp_invoice = self.env['crm.temporary.invoice'].with_context(report_source=report_source).create({
            'opportunity_id': self.lead_id.id,
            'terms_id': self.terms_id.id,
            'name': final_name,

            'is_preview': is_preview,
            'customer_name': self.customer_name,
            'title': self.title.id,
            'TRN':  self.trn if self.trn else '',
            'phone': self.customer_phone,
            'address': self.customer_address,
            'street': self.street,
            'city': self.city,
            'expected_delivery_date': self.expected_delivery_date,
            'state_id': self.state_id.id,
            'country_id': self.country_id.id,
            'override_car_id': self.override_car_id.id,
            'car_brand_name': self.car_brand_name,
            'car_brand_logo': self.car_brand_logo,
            'car_model_name': self.car_model_name,
            'car_chassis': self.car_chassis,
            'banking_profile_id': self.banking_profile_id.id,
            'bank_name': self.bank_name,
            'account_holder_name': self.account_holder_name,
            'account_name': self.account_name,
            'account_currency_id': self.account_currency_id.id,
            'iban': self.iban,
            'bic_swift': self.bic_swift,
            'account_number': self.account_number,
            'routing_code': self.routing_code,
            'payment_type': self.payment_type,

            'payment_type': self.payment_type,
            'cod_payment_method': self.cod_payment_method,
            'payment_cash': self.payment_cash,
            'payment_card': self.payment_card,
            'payment_bank_transfer': self.payment_bank_transfer,
            'payment_link': self.payment_link,
            'payment_cod': self.payment_cod,
            'payment_cheque': self.payment_cheque,
            'courier_charges': self.courier_charges,
            'delivery_type': self.delivery_type,
            'delivering_user_id': self.delivering_user.id if self.delivery_type == 'free_delivery' else False,
            'courier_partner': self.courier_partner.id,
            'show_car_details': self.show_car_details,
            'show_car_brand_column': self.show_car_brand_column,
            'show_car_model_column': self.show_car_model_column,
            'show_chassis_column': self.show_chassis_column,
            'show_reference_column': self.show_reference_column,
            'show_nature_of_part_column': self.show_nature_of_part_column,
            'show_header_banner': self.show_header_banner,
            'apply_vat_for_usd': self.apply_vat_for_usd,
            'discount_type': self.lead_id.discount_type or 'percentage',
            'discount_percentage': self.lead_id.discount_percentage or 0.0,
            'discount_fixed_amount': self.lead_id.discount_fixed_amount or 0.0,
            'product_name_display': self.product_name_display,
            'line_ids': [(0, 0, {
                'description': get_line_desc(line),
                'part_no': line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else ''),
                'nature': line.get_nature_of_part_display(),
                'quantity': line.quantity,
                'unit_price': line.price,
                'cost': line.cost,
                'other_charges': line.other_charges or 0.0,
                'discount': line.discount,
                'car_brand_name': line.car_brand_name,
                'car_model_name': line.car_model_name,
                'expected_delivery_date': self.expected_delivery_date if self.expected_delivery_date != 'custom' else line.expected_delivery_date,
            }) for line in self.selected_line_ids],
            'print_currency': self.print_currency,
        })

        if not is_preview:
            self.lead_id.write({
                'invoice_generated': True,
            })

        return temp_invoice


############################################################################################
    def _find_existing_matching_record(self, is_preview=True):
        """Search for an existing invoice/preview with the same data as wizard."""
        self.ensure_one()
        
        # Calculate expected totals to match against stored record
        lead = self.lead_id
        
        # Base subtotal BEFORE any discount.
        expected_base_total = sum(
            (line.price or 0.0) * (line.quantity or 0.0)
            for line in self.selected_line_ids
        )
        discount_type = lead.discount_type or 'percentage'
        discount_percentage = lead.discount_percentage or 0.0
        discount_fixed_amount = lead.discount_fixed_amount or 0.0

        if discount_type == 'line':
            expected_untaxed = sum(
                (line.price_after_discount or 0.0)
                for line in self.selected_line_ids
            )
            expected_discount = max(0.0, expected_base_total - expected_untaxed)
        else:
            expected_discount = 0.0
            if discount_type == 'percentage':
                expected_discount = expected_base_total * discount_percentage / 100.0
            elif discount_type == 'fixed':
                expected_discount = min(discount_fixed_amount, expected_base_total)
            
            expected_discount = max(0.0, min(expected_discount, expected_base_total))
            expected_untaxed = expected_base_total - expected_discount

        expected_vat = expected_untaxed * 0.05
        expected_grand_total = expected_untaxed + expected_vat + self.courier_charges

        # Search for all records for this opportunity, most recent first
        records = self.env['crm.temporary.invoice'].search([
            ('opportunity_id', '=', self.lead_id.id),
            ('is_preview', '=', is_preview),
        ], order='id desc')

        for record in records:
            # Compare header data, discount settings, display options and totals
            if (record.customer_name == self.customer_name and
                record.terms_id.id == self.terms_id.id and
                record.title.id == self.title.id and
                (record.TRN or '') == (self.trn or '') and
                (record.phone or '') == (self.customer_phone or '') and
                (record.address or '') == (self.customer_address or '') and
                record.banking_profile_id.id == (self.banking_profile_id.id if self.banking_profile_id else False) and
                (record.bank_name or '') == (self.bank_name or '') and
                (record.account_holder_name or '') == (self.account_holder_name or '') and
                (record.account_name or '') == (self.account_name or '') and
                record.account_currency_id.id == (self.account_currency_id.id if self.account_currency_id else False) and
                (record.iban or '') == (self.iban or '') and
                (record.bic_swift or '') == (self.bic_swift or '') and
                (record.account_number or '') == (self.account_number or '') and
                (record.routing_code or '') == (self.routing_code or '') and
                record.override_car_id.id == (self.override_car_id.id if self.override_car_id else False) and
                (record.car_brand_name or '') == (self.car_brand_name or '') and
                (record.car_model_name or '') == (self.car_model_name or '') and
                (record.car_chassis or '') == (self.car_chassis or '') and
                record.expected_delivery_date == self.expected_delivery_date and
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
                (record.delivering_user_id.id == self.delivering_user.id if self.delivery_type == 'free_delivery' else True) and
                record.courier_partner.id == self.courier_partner.id and
                record.show_car_details == self.show_car_details and
                record.show_car_brand_column == self.show_car_brand_column and
                record.show_car_model_column == self.show_car_model_column and
                record.show_chassis_column == self.show_chassis_column and
                record.show_header_banner == self.self.show_header_banner and
                record.show_reference_column == self.show_reference_column and
                record.show_nature_of_part_column == self.show_nature_of_part_column and
                record.show_header_banner == self.show_header_banner and
                record.product_name_display == self.product_name_display and
                record.discount_type == discount_type and
                abs(record.discount_percentage - discount_percentage) < 0.001 and
                abs(record.discount_fixed_amount - discount_fixed_amount) < 0.01 and
                abs(record.sub_total - expected_untaxed) < 0.01 and
                abs(record.discount_amount - expected_discount) < 0.01 and
                abs(record.grand_total - expected_grand_total) < 0.01):
                
                # Compare line count
                if len(record.line_ids) != len(self.selected_line_ids):
                    continue
                
                # Compare each line content
                match = True
                for inv_line, wizard_line in zip(record.line_ids, self.selected_line_ids):
                    # Description logic from _create_invoice_record
                    s_name = (wizard_line.spare_name_id.name if wizard_line.spare_name_id else '') or (wizard_line.spare_name or '')
                    epc_val = wizard_line.epc or ''
                    ref_val = wizard_line._get_reference_string() if hasattr(wizard_line, '_get_reference_string') else (wizard_line.reference.display_name if wizard_line.reference else '')
                    if self.product_name_display == 'epc':
                        wizard_desc = epc_val or s_name or ref_val or '-'
                    else:
                        wizard_desc = s_name or epc_val or ref_val or '-'
                    
                    wizard_line_delivery = self.expected_delivery_date if self.expected_delivery_date != 'custom' else wizard_line.expected_delivery_date
                    
                    if (inv_line.description != wizard_desc or
                        (inv_line.part_no or '') != (wizard_line._get_reference_string() if hasattr(wizard_line, '_get_reference_string') else (wizard_line.reference.display_name if wizard_line.reference else '')) or
                        (inv_line.nature or '') != (wizard_line.get_nature_of_part_display() or '') or
                        abs(inv_line.quantity - wizard_line.quantity) > 0.001 or
                        abs(inv_line.unit_price - wizard_line.price) > 0.01 or
                        abs(inv_line.discount - wizard_line.discount) > 0.001 or
                        abs(inv_line.cost - wizard_line.cost) > 0.01 or
                        inv_line.car_brand_name != wizard_line.car_brand_name or
                        inv_line.car_model_name != wizard_line.car_model_name or
                        inv_line.expected_delivery_date != wizard_line_delivery):
                        match = False
                        break
                
                if match:
                    return record
        return False

