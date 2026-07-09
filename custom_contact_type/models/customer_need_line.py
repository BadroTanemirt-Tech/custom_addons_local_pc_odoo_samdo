from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
import logging
from datetime import timedelta

_logger = logging.getLogger(__name__)

class CustomerNeedLine(models.Model):
    _name = 'customer.need.line'
    _description = 'Customer Need Line'
    _order = 'sequence, id'

    sequence = fields.Integer(string='N',readonly=True)
    lead_id = fields.Many2one('crm.lead', string='Lead', required=True, ondelete='cascade')
    car_id = fields.Many2one('customer.car', string='Car',domain="[('partner_id', '=', parent.partner_id)]",required=False)
    car_brand_name = fields.Char(string='Car Brand',related='car_id.brand_id.name',readonly=True,store=True)
    car_model_name = fields.Char(string='Car Model', related='car_id.model_id.name',readonly=True,store=True)
    car_year = fields.Char(string='Year', related='car_id.year', readonly=True, store=True)
    spare_name_id = fields.Many2one('spare.part.master.name.v2', string='Spare Name')  
    spare_name = fields.Char(string='Spare Name (text)',related='spare_name_id.name')
    #reference = fields.Char(string='Reference')


    #reference = fields.Many2one('product.product', string='Reference (Inventory)')
    #unlisted_reference = fields.Char(string='New / Unlisted Reference')
    #reference_backup = fields.Char(string='Reference Backup', readonly=True)
    reference = fields.Reference(
        selection=[
            ('product.product', 'Inventory Product'),
            ('product.on.hold', 'Product On Hold'),
        ],
        string='Reference',
        help='Select an inventory product or an on-hold product reference.',
    )
    unlisted_reference = fields.Char(string='Legacy Reference', readonly=True,
        help='Legacy text reference saved from older customer need records.')
    reference_text = fields.Char(string='Reference Text', compute='_compute_reference_text', store=True)

    quantity = fields.Float(string='Quantity', default=1.0)
    epc = fields.Char(string='EPC')
    item_image = fields.Image(string="Item Image")
    currency_id = fields.Many2one('res.currency', string='Currency', compute='_compute_currency_id', store=False)
    cost = fields.Monetary(string='Cost', currency_field='currency_id')
    other_charges = fields.Monetary(string='Other Charges', currency_field='currency_id', default=0.0)
    price = fields.Monetary(string='Price', currency_field='currency_id')
    cost_aed = fields.Float(string='Cost AED',compute='_compute_cost_and_price_aed',store=False,digits='Product Price')
    price_aed = fields.Float(string='Price AED',compute='_compute_cost_and_price_aed',store=False,digits='Product Price')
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
    ], string='Expected Delivery', required=False)
    expected_delivery_editable = fields.Boolean(string='Expected Delivery Editable',compute='_compute_expected_delivery_editable',store=False)
    usd_currency_id = fields.Many2one('res.currency',string='USD Currency',compute='_compute_usd_currency_id',store=False,help="USD currency for price in dollars")
    price_usd = fields.Monetary(string='Price $',currency_field='usd_currency_id',help="Price in US Dollars")
    show_price_usd = fields.Boolean(string='Show Price USD',compute='_compute_show_price_usd',store=False,help="Whether to show the Price $ column based on vendor selection")
    nature_of_the_part = fields.Selection([
        ('org', 'ORG'),
        ('oem', 'OEM'),
        ('aftermarket', 'Aftermarket'),
        ('used_parts', 'Used Parts Aftermarket'),
        ('used_parts_org', 'Used Parts ORG'),
        ('used_parts_oem', 'Used Parts OEM')
    ],string='Nature of the Part',help="How this contact was acquired.")
    status = fields.Selection([
        ('not_delivered', 'Not Delivered'),
        ('delivered', 'Delivered')
    ], string='Status', default='not_delivered')

    proposed_price = fields.Monetary(string='Proposed Price', currency_field='currency_id')
    supplier = fields.Char(string='Supplier')
    vendor_company_id = fields.Many2one('vendor.list.names',string='Vendor',ondelete='set null')
    description = fields.Text(string='Description')
    last_update = fields.Datetime(string='Last Update', readonly=True, default=fields.Datetime.now)
    old_spare_name_id = fields.Many2one('spare.part.master.name', string='Old Spare Name (Migration)', readonly=True)
    discount = fields.Float(string='Discount (%)', default=0.0)
    price_after_discount = fields.Monetary(string='Price After Discount',currency_field='currency_id',compute='_compute_price_after_discount',store=True)

    def get_nature_of_part_display(self):
        """Get the display value for nature_of_the_part field"""
        self.ensure_one()
        if not self.nature_of_the_part:
            return '-'
        return dict(self._fields['nature_of_the_part'].selection).get(self.nature_of_the_part, self.nature_of_the_part)

    def _compute_reference_text(self):
        for line in self:
            if not line.reference:
                line.reference_text = line.unlisted_reference or False
                continue
            reference = line.reference
            if reference._name == 'product.product':
                line.reference_text = reference.default_code or reference.name
            elif reference._name == 'product.on.hold':
                line.reference_text = reference.reference or reference.product_name or reference.epc_name or reference.display_name
            else:
                line.reference_text = reference.display_name

    def _get_reference_string(self):
        self.ensure_one()
        if not self.reference:
            return self.unlisted_reference or False
        reference = self.reference
        if reference._name == 'product.product':
            return reference.default_code or reference.name
        if reference._name == 'product.on.hold':
            return reference.reference or reference.product_name or reference.epc_name or reference.display_name
        return reference.display_name

    def _sync_expected_delivery_to_wizards(self):
        """Propagate delivery changes to proposal wizard records that include this line."""
        for line in self:
            if not line.id:
                continue
            wizards = self.env['crm.proposal.wizard'].search([
                ('selected_line_ids', 'in', line.id)
            ])
            for wizard in wizards:
                wizard._sync_expected_delivery_from_lines()

    #@api.model
    #def create(self, vals):
     #   line = super().create(vals)
      #  if 'expected_delivery_date' in vals:
       #     line._sync_expected_delivery_to_wizards()
        #return line

    def write(self, vals):
        result = super().write(vals)
        if 'expected_delivery_date' in vals:
            self._sync_expected_delivery_to_wizards()
        if not self.env.context.get('skip_create_product_on_hold'):
            self._create_product_on_hold_if_missing()
        return result

    @api.depends('price', 'discount', 'quantity')
    def _compute_price_after_discount(self):
        for line in self:
            if line.discount > 0:
                line.price_after_discount = (line.price * line.quantity) * (1 - (line.discount / 100.0))
            else:
                line.price_after_discount = line.price * line.quantity

    @api.depends('cost', 'price', 'lead_id.custom_currency', 'lead_id.exchange_rate')
    def _compute_cost_and_price_aed(self):
        """Compute AED equivalents for cost and price when lead currency is USD."""
        for line in self:
            try:
                if line.lead_id and line.lead_id.custom_currency == 'USD' and line.lead_id.exchange_rate:
                    rate = float(line.lead_id.exchange_rate) if line.lead_id.exchange_rate else 1.0
                    line.cost_aed = (line.cost or 0.0) * rate
                    line.price_aed = (line.price or 0.0) * rate
                else:
                    # If not in USD, show same values (assume already in AED)
                    line.cost_aed = line.cost or 0.0
                    line.price_aed = line.price or 0.0
            except Exception:
                _logger.exception('Failed to compute AED values for customer.need.line %s', line.id)
                line.cost_aed = 0.0
                line.price_aed = 0.0

    @api.depends('lead_id.stage_id', 'vendor_company_id', 'cost', 'price', 'nature_of_the_part')
    def _compute_expected_delivery_editable(self):
        for line in self:
            has_vendor = bool(line.vendor_company_id)
            has_cost = line.cost is not None and line.cost >= 0
            has_price = line.price is not None and line.price >= 0
            # Do not require nature_of_the_part to make the field selectable;
            # nature is required only when a delivery date is set (enforced elsewhere).
            line.expected_delivery_editable = bool(has_vendor and has_cost and has_price)

    def _can_select_expected_delivery_date(self, stage_name=False):
        self.ensure_one()
        if not stage_name and self.lead_id and self.lead_id.stage_id:
            stage_name = self.lead_id.stage_id.name

        has_vendor = bool(self.vendor_company_id)
        has_cost = self.cost is not None and self.cost >= 0
        has_price = self.price is not None and self.price >= 0

        result = bool(has_vendor and has_cost and has_price)

        import logging
        _logger_line = logging.getLogger(__name__)
        if stage_name == 'Proposal Sent':
            _logger_line.info(f"Line {self.id} _can_select_expected_delivery_date:")
            _logger_line.info(f"  has_vendor={has_vendor}")
            _logger_line.info(f"  has_cost={has_cost} (cost={self.cost})")
            _logger_line.info(f"  has_price={has_price} (price={self.price})")
            _logger_line.info(f"  result={result}")

        return result

    @api.constrains('expected_delivery_date')
    def _check_expected_delivery_date_selection(self):
        for line in self:
            if line.expected_delivery_date and not line._can_select_expected_delivery_date():
                raise ValidationError(_(
                    "Expected Delivery can only be selected after vendor sourcing is complete and availability is confirmed."
                ))
            if not line.expected_delivery_date and line._can_select_expected_delivery_date() and line.lead_id and line.lead_id.stage_id and line.lead_id.stage_id.name == 'Proposal Sent':
                raise ValidationError(_(
                    "Expected Delivery is required before sending the proposal."
                ))

    @api.depends('vendor_company_id')
    def _compute_usd_currency_id(self):
        """Get USD currency"""
        usd_currency = self.env['res.currency'].search([('name', '=', 'USD')], limit=1)
        usd_currency_id = usd_currency.id if usd_currency else False
        for record in self:
            record.usd_currency_id = usd_currency_id

    @api.depends('lead_id.custom_currency', 'lead_id.company_currency')
    def _compute_currency_id(self):
        """Return USD currency when the parent lead uses custom_currency == 'USD', otherwise return company currency."""
        usd = self.env['res.currency'].search([('name', '=', 'USD')], limit=1)
        for rec in self:
            if rec.lead_id and rec.lead_id.custom_currency == 'USD' and usd:
                rec.currency_id = usd.id
            elif rec.lead_id and rec.lead_id.company_currency:
                rec.currency_id = rec.lead_id.company_currency.id
            else:
                rec.currency_id = False
    
    @api.depends('vendor_company_id', 'vendor_company_id.deals_in_dollar')
    def _compute_show_price_usd(self):
        """Show Price USD column if vendor deals in dollar"""
        for record in self:
            if record.vendor_company_id:
                # Read deals_in_dollar directly from the vendor
                record.show_price_usd = record.vendor_company_id.deals_in_dollar
            else:
                record.show_price_usd = False
    
    @api.onchange('vendor_company_id')
    def _onchange_vendor_company_id(self):
        if self.vendor_company_id:
            self.supplier = self.vendor_company_id.complete_name
            # Update show_price_usd when vendor changes
            self._compute_show_price_usd()
        else:
            self.supplier = False
            self.show_price_usd = False

    @api.constrains('cost', 'price', 'spare_name_id', 'nature_of_the_part', 'vendor_company_id')
    def _check_spare_details_on_pricing(self):
        """
        Ensures that if either cost or price is entered, then related pricing
        and vendor fields are also required.
        """
        for line in self:
            if line.cost > 0 or line.price > 0:
                required_fields = {
                    #'nature_of_the_part': "The 'Nature of the Part' is required.",
                    'vendor_company_id': "The 'Company/Vendor' is required.",
                    'cost': "The 'Cost' is required if you enter a Price.",
                    'price': "The 'Price' is required if you enter a Cost."
                }
                error_messages = []
                for field_name, message in required_fields.items():
                    if not getattr(line, field_name) or (isinstance(getattr(line, field_name), (int, float)) and getattr(line, field_name) <= 0):
                        error_messages.append(message)
                if error_messages:
                    raise ValidationError(_("Please complete all required fields for this line:\n- %s") % "\n- ".join(error_messages))

    @api.model
    def _migrate_spare_names_to_v2(self):
        _logger.info("Start migrating spare parts names from V1 to V2...")        
        old_records = self.search([('old_spare_name_id', '!=', False), ('spare_name_id', '=', False)])        
        migrated_count = 0
        failed_count = 0        
        for record in old_records:
            try:
                old_name = record.old_spare_name_id.name                
                v2_name = self.env['spare.part.master.name.v2'].search([('name', '=', old_name)], limit=1)
                if not v2_name:
                    v2_name = self.env['spare.part.master.name.v2'].create({'name': old_name})
                    _logger.info(f"A new name was created in V2 : {old_name}")                
                record.spare_name_id = v2_name.id
                migrated_count += 1                
            except Exception as e:
                _logger.error(f"Failed to migrate record {record.id}: {str(e)}")
                failed_count += 1
        _logger.info(f"Migration completed. {migrated_count} records migrated, {failed_count} records failed.")
        return {'migrated': migrated_count, 'failed': failed_count}
        
    def write(self, vals):
        if vals:
            vals['last_update'] = fields.Datetime.now()
        
        res = super(CustomerNeedLine, self).write(vals)
        
        # if 'vendor_company_id' in vals:
        #     self._check_and_create_vendor_activity()

        if 'reference' in vals:
            self._check_part_number_frequency()

        self._create_product_on_hold_if_missing()
        return res

    def _check_and_create_vendor_activity(self):
        """
        Creates an activity for Shehna if a vendor is selected and 
        no activity has been created for this opportunity yet.
        """
        leads_to_update = self.env['crm.lead']
        for line in self:
            if line.vendor_company_id and line.lead_id and not line.lead_id.vendor_pricing_activity_created:
                leads_to_update |= line.lead_id
                
        if not leads_to_update:
            return
            
        shehna_user = self.env['res.users'].search([('name', 'ilike', 'Shehna')], limit=1)
        user_id = shehna_user.id if shehna_user else self.env.user.id
        
        todo_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        if not todo_type:
            todo_type = self.env['mail.activity.type'].search([('name', 'ilike', 'To Do')], limit=1)
            
        activity_type_id = todo_type.id if todo_type else False
        
        if activity_type_id:
            date_deadline = fields.Date.context_today(self) + timedelta(days=1)
            crm_lead_model_id = self.env['ir.model']._get('crm.lead').id
            
            for lead in leads_to_update:
                if lead.vendor_pricing_activity_created:
                    continue 
                    
                self.env['mail.activity'].create({
                    'activity_type_id': activity_type_id,
                    'summary': 'Please check the price and availability',
                    'date_deadline': date_deadline,
                    'user_id': user_id,
                    'res_model_id': crm_lead_model_id,
                    'res_id': lead.id,
                })
                lead.vendor_pricing_activity_created = True


    def action_open_car_details(self):
        """
        This method opens a wizard to show the details of the selected car.
        """
        self.ensure_one()
        if not self.car_id:
            raise UserError(_("Please select a car first to see its details."))
        wizard = self.env['crm.car.details.wizard'].create({
            'car_id': self.car_id.id,
        })
        return {
            'name': _('Car Details'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.car.details.wizard',
            'view_mode': 'form',
            'target': 'new',
            'res_id': wizard.id,
            'context': {
                'default_car_id': self.car_id.id,
            }
        }
    
    @api.onchange('lead_id')
    def _onchange_lead_id_compute_sequence(self):
        if self.lead_id and not self.id:
            # Avoid querying with NewId during unsaved opportunity creation.
            if not self.lead_id._origin.id:
                self.sequence = 1
                return
            existing_lines = self.search([('lead_id', '=', self.lead_id.id)])
            max_sequence = max(existing_lines.mapped('sequence') or [0])
            self.sequence = max_sequence + 1

    def action_duplicate_line(self):
        self.ensure_one()
        new_vals = {
            'lead_id': self.lead_id.id,
            'car_id': self.car_id.id,
            'car_brand_name': self.car_brand_name,
            'car_model_name': self.car_model_name,
            'spare_name_id': self.spare_name_id.id if self.spare_name_id else False,
            'reference': (self.reference._name, self.reference.id) if self.reference else False,
            'quantity': self.quantity,
            'epc': self.epc,
            'item_image': self.item_image,
            'cost': self.cost,
            'price': self.price,
            'discount': self.discount,
            'price_usd': self.price_usd,
            'nature_of_the_part': self.nature_of_the_part,
            'proposed_price': self.proposed_price,
            'supplier': self.supplier,
            'vendor_company_id': self.vendor_company_id.id if self.vendor_company_id else False,
            'description': self.description,
        }
        return self.create(new_vals)

    @api.model_create_multi
    def create(self, vals_list):
        leads_to_update = {}
        for vals in vals_list:
            lead_id = vals.get('lead_id')
            if lead_id:
                if lead_id not in leads_to_update:
                    lead = self.env['crm.lead'].browse(lead_id)
                    leads_to_update[lead_id] = {
                        'lead': lead,
                        'current_seq': lead.last_need_sequence or 0
                    }
                new_sequence = leads_to_update[lead_id]['current_seq'] + 1
                vals['sequence'] = new_sequence
                leads_to_update[lead_id]['current_seq'] = new_sequence

        new_lines = super(CustomerNeedLine, self).create(vals_list)

        for line, vals in zip(new_lines, vals_list):
            if 'expected_delivery_date' in vals:
                line._sync_expected_delivery_to_wizards()        
        
        for lead_id, data in leads_to_update.items():
            lead = data['lead']
            if lead.last_need_sequence != data['current_seq']:
                lead.with_context(mail_notrack=True, mail_create_nosubscribe=True).write({'last_need_sequence': data['current_seq']})
        
        # new_lines._check_and_create_vendor_activity()
        new_lines._check_part_number_frequency()
        if hasattr(new_lines, '_create_product_on_hold_if_missing') and not new_lines.env.context.get('skip_create_product_on_hold'):
            new_lines._create_product_on_hold_if_missing()

        return new_lines
        
    def unlink(self):
        leads_to_resequence = self.mapped('lead_id')
        res = super().unlink()
        if leads_to_resequence:
            leads_to_resequence._resequence_customer_needs()
        return res  

######################################
    '''@api.onchange('reference')
    def _onchange_reference_fill_from_product(self):
        """When reference (Part Number) is entered, try to auto-fill EPC and Spare Name from product data."""
        if not self.reference:
            return
        ref = (self.reference or '').strip()
        if not ref:
            return
        # Try exact match on product.product.default_code first, then product.template default_code
        product = self.env['product.product'].search([('default_code', '=ilike', ref)], limit=1)
        if not product:
            template = self.env['product.template'].search([('default_code', '=ilike', ref)], limit=1)
            if template:
                product = template.product_variant_ids[:1]
        if product:
            tmpl = product.product_tmpl_id if hasattr(product, 'product_tmpl_id') else product
            if tmpl and tmpl.epc:
                self.epc = tmpl.epc
            if tmpl and tmpl.name:
                m2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(tmpl.name)
                if m2:
                    self.spare_name_id = m2.id
            if tmpl and hasattr(tmpl, 'standard_price') and tmpl.standard_price:
                self.cost = tmpl.standard_price
            if tmpl and hasattr(tmpl, 'list_price') and tmpl.list_price:
                self.price = tmpl.list_price'''
    
    @api.onchange('reference')
    def _onchange_reference_fill_from_product(self):
        """When reference is selected from Inventory, auto-fill details."""
        if not self.reference:
            return

        reference = self.reference
        if reference._name == 'product.product':
            product = reference
            tmpl = product.product_tmpl_id if hasattr(product, 'product_tmpl_id') else product
            if tmpl and tmpl.epc:
                self.epc = tmpl.epc
            if tmpl and tmpl.name:
                m2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(tmpl.name)
                if m2:
                    self.spare_name_id = m2.id
            if hasattr(tmpl, 'standard_price') and tmpl.standard_price:
                self.cost = tmpl.standard_price
            if hasattr(tmpl, 'list_price') and tmpl.list_price:
                self.price = tmpl.list_price
        elif reference._name == 'product.on.hold':
            poh = reference
            if poh.epc_name:
                self.epc = poh.epc_name
            if poh.product_name:
                m2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(poh.product_name)
                if m2:
                    self.spare_name_id = m2.id
            if poh.price is not None:
                self.price = poh.price
            if poh.cost is not None:
                self.cost = poh.cost

    @api.onchange('unlisted_reference')
    def _onchange_unlisted_reference_check(self):
        """Check if manually typed reference exists in inventory."""
        if self.unlisted_reference:
            ref = self.unlisted_reference.strip()
            product = self.env['product.product'].search([('default_code', '=ilike', ref)], limit=1)
            if product:
                self.reference = product
                self.unlisted_reference = False    

####################################


    '''def action_open_part_analysis(self):
        """Opens the Part Number Analysis wizard for the current line's reference."""
        self.ensure_one()
        if not self.reference:
            raise UserError(_("Please enter a Part Number first."))
        return {
            'name': _('Part Number Analysis'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.part.opp.details.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_reference': self.reference,
            }
        }''' 
    def action_open_part_analysis(self):
        self.ensure_one()
        ref = self._get_reference_string()
        if not ref:
            raise UserError(_("Please enter a Part Number first."))
        return {
            'name': _('Part Number Analysis'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.part.opp.details.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_reference': ref,
            }
        }
    
    ########################################



    def _check_part_number_frequency(self):
        """Check part number frequency and notify users/opportunities when duplicated."""
        ref_to_references = {}
        for line in self:
            if not line.lead_id:
                continue

            ref = line._get_reference_string() or ''
            ref = ref.strip()
            if not ref or ref.lower() in ('n/a', 'na'):
                continue

            ref_to_references.setdefault(ref, []).append(line)

        if not ref_to_references:
            return

        for ref in ref_to_references:
            domain = [
                ('reference_text', '=ilike', ref),
                ('lead_id', '!=', False),
                ('lead_id.type', '=', 'opportunity'),
                ('lead_id.is_in_lost_stage', '=', False),
                ('lead_id.stage_id.is_won', '=', False),
            ]

            usage_count = self.env['customer.need.line'].search_count(domain)
            if usage_count <= 2:
                continue

            grouped = self.env['customer.need.line'].read_group(
                domain=domain,
                fields=['lead_id'],
                groupby=['lead_id'],
                lazy=False,
            )
            related_lead_ids = [g['lead_id'][0] for g in grouped if g.get('lead_id')]
            related_leads = self.env['crm.lead'].browse(related_lead_ids)
            lead_names = sorted(set(related_leads.mapped('name')))
            lead_names_text = ', '.join(lead_names) if lead_names else _('N/A')

            message_html = _(
                'This Part Number: %(ref)s has appeared %(count)s times. '
                'These are the Opportunities where it was mentioned: %(leads)s'
            ) % {'ref': ref, 'count': usage_count, 'leads': lead_names_text}
            toast_message = _(
                'This Part Number: %(ref)s has appeared %(count)s times. '
                'Opportunities: %(leads)s'
            ) % {'ref': ref, 'count': usage_count, 'leads': lead_names_text}

            notify_group = self.env.ref('custom_contact_type.group_part_number_notification', raise_if_not_found=False)
            notify_users = self.env['res.users']
            if notify_group:
                notify_users = self.env['res.users'].search([('groups_id', 'in', notify_group.id)])

            for user in notify_users:
                try:
                    user._bus_send('simple_notification', {
                        'type': 'warning',
                        'title': _('High Demand Part Number Alert'),
                        'message': toast_message,
                        'sticky': True,
                    })
                except Exception:
                    _logger.exception('Failed to send part number notification to user %s', user.id)

            if related_leads:
                for related_lead in related_leads:
                    related_lead.message_post(
                        body=message_html,
                        message_type='comment',
                        subtype_xmlid='mail.mt_note',
                    )
                    _logger.info(
                        'High demand part number alert for lead %s (%s): %s',
                        related_lead.id,
                        related_lead.name,
                        message_html,
                    )


    @api.constrains('car_id', 'lead_id')
    def _check_car_required_for_customer_type(self):
        """
        Enforce car field mandatory for non-Shop and non-Wholesale customer types.
        """
        optional_partner_types = ['whole_sales', 'wholesales']
        for line in self:
            if not line.lead_id:
                continue
            partner_type = line.lead_id.partner_custom_type or line.lead_id.partner_id.partner_custom_type
            if not line.car_id and partner_type not in optional_partner_types:
                raise ValidationError(
                    _(
                        "Vehicle information is required for opportunities unless the customer type is Shop or Wholesale."
                    )
                )