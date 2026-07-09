from datetime import timedelta
from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from odoo.osv import expression
import re
import logging
from .crm_lead_timer_mixin import CRMLeadTimerMixin
from .crm_lead_color_mixin import CRMLeadColorMixin
from .crm_lead_phone_mixin import CRMLeadPhoneMixin
from .crm_lead_reminder_mixin import CRMLeadReminderMixin
from .crm_lead_automation_mixin import CRMLeadAutomationMixin
from .crm_lead_car_mixin import CRMLeadCarMixin
from .crm_lead_call_mixin import CRMLeadCallMixin
from .crm_lead_financial_mixin import CRMLeadFinancialMixin
from .crm_lead_vendor_mixin import CRMLeadVendorMixin
import time

_logger = logging.getLogger(__name__)

class CRMLead(models.Model, CRMLeadTimerMixin, CRMLeadColorMixin, CRMLeadPhoneMixin,CRMLeadReminderMixin, CRMLeadAutomationMixin, CRMLeadCarMixin,CRMLeadFinancialMixin, CRMLeadVendorMixin, CRMLeadCallMixin):
    _inherit = 'crm.lead'
    # ==================== SEARCH FIELDS ====================
    global_search = fields.Char(string="Global Search", search='_search_global', store=False)
    date_from = fields.Date(string="Date From", search='_search_date_from', store=False)
    date_to = fields.Date(string="Date To", search='_search_date_to', store=False)

    # ==================== FINANCIAL FIELDS ====================
    expected_revenue = fields.Monetary(string='Expected Revenue',compute='_compute_revenue_and_cost_from_lines',readonly=True,store=True,currency_field='company_currency',tracking=True)
    expected_cost = fields.Monetary(string='Expected Cost',compute='_compute_revenue_and_cost_from_lines',readonly=True,store=True,currency_field='company_currency')
    total_other_charges = fields.Monetary(string='Other Charges',compute='_compute_revenue_and_cost_from_lines',readonly=True,store=True,currency_field='company_currency')
    total_other_charges_aed = fields.Monetary(string='Other Charges AED', compute='_compute_total_cost_and_price_aed', store=True, currency_field='aed_currency_id')
    custom_currency = fields.Selection(
        [('USD', 'USD'), ('AED', 'AED')],
        default='AED',
        required=True,
        help='Use this custom currency to calculate the AED conversions for this lead.'
    )
    exchange_rate = fields.Float(string='Exchange Rate 1$ To :',default=1.0,help='Exchange rate to convert USD values into AED when custom currency is USD.')
    aed_currency_id = fields.Many2one('res.currency',string='AED Currency',compute='_compute_aed_currency_id',store=True,readonly=True)
    total_cost_aed = fields.Monetary(string='Total Cost AED',compute='_compute_total_cost_and_price_aed', store=True,currency_field='aed_currency_id')
    total_price_aed = fields.Monetary(string='Total Price AED',compute='_compute_total_cost_and_price_aed',store=True,currency_field='aed_currency_id')
    expected_revenue_after_discount_aed = fields.Monetary(string='Total Price After Discount AED',compute='_compute_total_cost_and_price_aed',store=True,currency_field='aed_currency_id')
    # ==================== VENDOR FIELDS ====================
    first_vendor_id = fields.Many2one('vendor.list.names',string='First Vendor',compute='_compute_first_vendor_details',store=True)
    vendor_type = fields.Selection(related='first_vendor_id.vendor_type',string='Vendor Type',store=True, readonly=True)
    # ==================== UI CONTROL FIELDS ====================
    show_download_customer_needs_button = fields.Boolean(string='Show Download Customer Needs',compute='_compute_show_download_button')
    show_stage_buttons = fields.Boolean(string='Show Stage Buttons', compute='_compute_show_stage_buttons', store=False)
    show_proposal_button = fields.Boolean(string='Show Proposal Button', compute='_compute_show_buttons', store=False)
    show_resend_button = fields.Boolean(string='Show Resend Button', compute='_compute_show_buttons', store=False)
    # ==================== CALL BUTTONS ====================
    show_call_1_button = fields.Boolean(string="Show Call 1", compute='_compute_show_buttons', store=False)
    show_recall_1_button = fields.Boolean(string="Show Recall 1", compute='_compute_show_buttons', store=False)
    show_call_2_button = fields.Boolean(string="Show Call 2", compute='_compute_show_buttons', store=False)
    show_recall_2_button = fields.Boolean(string="Show Recall 2", compute='_compute_show_buttons', store=False)
    show_call_3_button = fields.Boolean(string="Show Call 3", compute='_compute_show_buttons', store=False)
    show_recall_3_button = fields.Boolean(string="Show Recall 3", compute='_compute_show_buttons', store=False)
    # ==================== CALL TRACKING ====================
    call_1_done = fields.Boolean(string="Call 1 Done", default=False, copy=False)
    call_2_done = fields.Boolean(string="Call 2 Done", default=False, copy=False)
    call_3_done = fields.Boolean(string="Call 3 Done", default=False, copy=False)
    call_1_pressed_date = fields.Datetime(string='Call 1 Pressed Date', readonly=True, copy=False)
    call_2_pressed_date = fields.Datetime(string='Call 2 Pressed Date', readonly=True, copy=False)
    call_3_pressed_date = fields.Datetime(string='Call 3 Pressed Date', readonly=True, copy=False)
    # ==================== STAGE TRACKING ====================
    last_stage_id = fields.Many2one('crm.stage', string='Last Stage', readonly=True)
    # ==================== PROPOSAL FIELDS ====================
    proposal_sent = fields.Boolean(string="Proposal Sent", default=False, copy=False, readonly=True)
    can_set_invoice = fields.Boolean(string="Can Set Invoice", compute='_compute_can_set_invoice')
    first_proposal_attachment_id = fields.Many2one('ir.attachment', string='First Proposal Attachment', copy=False)
    last_proposal_attachment_id = fields.Many2one('ir.attachment', string='Last Proposal Attachment', copy=False)
    proposal_generated_count = fields.Integer(string='Proposal Generated Count', default=0, copy=False)
    lost_reason_category_id = fields.Many2one('crm.lost.reason.category', string='Lost Reason Category', related='lost_reason_id.x_category_id', store=True)
    is_in_lost_stage = fields.Boolean(string="Is in Lost Stage", compute='_compute_is_in_lost_stage', store=True)
    # ==================== PARTNER FIELDS ====================
    partner_custom_type = fields.Selection(related='partner_id.partner_custom_type',string='Contact Type',store=True,readonly=True)
    mobile_country_id = fields.Many2one('res.country', string='Mobile Country', store=True)
    # ==================== DISPLAY FIELDS ====================
    formatted_create_date = fields.Char(string="Creation Date", compute='_compute_formatted_create_date', store=True)
    # ==================== INITIALIZATION & HOOKS ====================

    @api.model_create_multi
    def create(self, vals_list):
        """Create CRM leads with validation and initialization"""
        for vals in vals_list:
            if vals.get('mobile'):
                vals['mobile'] = re.sub(r'\s+', '', vals['mobile'])
            if vals.get('phone'):
                vals['phone'] = re.sub(r'\s+', '', vals['phone'])
            if vals.get('phone_selection') and not vals.get('phone'):
                vals['phone'] = vals['phone_selection']
            if vals.get('type') == 'opportunity':
                if not vals.get('phone_selection') and not vals.get('phone') and not vals.get('mobile'):
                    raise UserError(_('You must select a phone number from the search field to create an opportunity.'))
                if not vals.get('customer_need_line_ids'):
                    raise UserError(_('You must add at least one customer need line to create an opportunity.'))
                vals['name'] = self.env['ir.sequence'].next_by_code('crm.lead.opportunity') or _('New')
                if 'stage_entry_date' not in vals:
                    vals['stage_entry_date'] = fields.Datetime.now()
                if 'stage_id' in vals:
                    vals['last_stage_id'] = vals['stage_id']
        return super(CRMLead, self).create(vals_list)

    def write(self, vals):
        """Handle stage changes and updates"""
        old_stage_ids = {}
        new_stage = False
        
        if 'mobile' in vals and vals['mobile']:
             vals['mobile'] = re.sub(r'\s+', '', vals['mobile'])
        if 'phone' in vals and vals['phone']:
             vals['phone'] = re.sub(r'\s+', '', vals['phone'])

        if vals.get('phone_selection'):
            vals['phone'] = vals['phone_selection']
        
        # Validation: Ensure at least one customer need line exists for opportunities
        if 'customer_need_line_ids' in vals:
            for lead in self:
                if lead.type == 'opportunity':
                    lines_commands = vals.get('customer_need_line_ids', [])
                    current_lines_count = len(lead.customer_need_line_ids)
                    
                    final_count = current_lines_count
                    for cmd in lines_commands:
                        if cmd[0] == 0: # Create
                            final_count += 1
                        elif cmd[0] == 2 or cmd[0] == 3: # Delete or Remove
                            final_count -= 1
                        elif cmd[0] == 5: # Clear all
                            final_count = 0
                        elif cmd[0] == 6: # Replace
                            final_count = len(cmd[2])
                    
                    if final_count <= 0:
                        raise UserError(_('An opportunity must have at least one customer need line.'))

        if 'stage_id' in vals:
            new_stage = self.env['crm.stage'].browse(vals['stage_id'])
            
            for lead in self:
                old_stage_ids[lead.id] = lead.stage_id.id
                old_stage_name = lead.stage_id.name if lead.stage_id else ''
                new_stage_name = new_stage.name if new_stage else ''
                
                if new_stage_name == 'Proposal Sent':
                    vals['proposal_sent'] = False
                    _logger.info(f"Opportunity {lead.name} moved to Proposal Sent stage - proposal_sent reset to False")
        
        # Logic to reset probability if moving OUT of Lost stage
        if 'stage_id' in vals:
            lost_stage = self.env['crm.stage'].search([('name', '=ilike', 'Lost')], limit=1)
            if lost_stage:
                for lead in self:
                    if lead.stage_id.id == lost_stage.id and vals['stage_id'] != lost_stage.id:
                        if 'probability' not in vals:
                            vals['probability'] = False # Trigger recalculation

        result = super(CRMLead, self).write(vals)
        
        if 'stage_id' in vals:
            # Batch update leads when stage changes
            leads_to_update = self.env['crm.lead']
            for lead in self:
                old_stage_id = old_stage_ids.get(lead.id)
                new_stage_id = lead.stage_id.id if lead.stage_id else False
                if old_stage_id != new_stage_id:
                    leads_to_update |= lead
            
            if leads_to_update:
                update_vals = {
                    'stage_entry_date': fields.Datetime.now(),
                    'last_stage_id': vals['stage_id'],
                    'call_1_done': False,
                    'call_2_done': False,
                    'call_3_done': False,
                    'call_1_pressed_date': False,
                    'call_2_pressed_date': False,
                    'call_3_pressed_date': False,
                }
                super(CRMLead, leads_to_update).write(update_vals)
                # Force recompute color state after stage change
                for lead in leads_to_update:
                    lead._compute_card_color_state()
                    lead._compute_card_color_code()
        
        if 'customer_need_line_ids' in vals:
            for lead in self:
                lead._check_and_move_stage()
        
        return result

    # ==================== PARTNER & CONTACT ONCHANGE ====================

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        """When partner changes, update phone and car info"""
        if self.partner_id:
            self.phone = self.partner_id.phone
            self.mobile = self.partner_id.mobile
            if self.partner_id.customer_car_ids:
                self.selected_customer_car_id = self.partner_id.customer_car_ids[0].id
            else:
                self.selected_customer_car_id = False
        else:
            self.selected_customer_car_id = False

    @api.onchange('phone')
    def _onchange_phone_search_partner(self):
        """When phone changes, search for matching partner"""
        if self.phone and not self.partner_id:
            self._fill_contact_info_by_phone(self.phone)

    @api.onchange('mobile')
    def _onchange_mobile_search_partner(self):
        """When mobile changes, search for matching partner"""
        if self.mobile and not self.partner_id:
            partner = self.env['res.partner'].search([
                ('mobile', '=', self.mobile)
            ], limit=1)
            if partner:
                self.partner_id = partner
                if self._is_auto_generated_contact_name(self.partner_name) and partner.name:
                    self.partner_name = partner.name
                if not self.email_from and partner.email:
                    self.email_from = partner.email
                if hasattr(partner, 'customer_car_ids') and partner.customer_car_ids and not self.selected_customer_car_id:
                    self.selected_customer_car_id = partner.customer_car_ids[0]

    def _check_customer_need_lines_for_proposal(self, stage_name=False):
        """Ensure every customer need line has an expected delivery date before proposal actions."""
        if not stage_name:
            stage_name = self.stage_id.name if self.stage_id else False
        
        _logger.info(f"=== PROPOSAL VALIDATION START for {self.name} ===")
        _logger.info(f"Stage name: {stage_name}, Current stage: {self.stage_id.name if self.stage_id else 'None'}")
        _logger.info(f"Total lines: {len(self.customer_need_line_ids)}")
        
        missing_lines = []
        missing_nature_lines = []
        for idx, line in enumerate(self.customer_need_line_ids):
            has_vendor = bool(line.vendor_company_id)
            has_cost = line.cost is not None and line.cost > 0
            has_price = line.price is not None and line.price > 0
            has_delivery = bool(line.expected_delivery_date)
            has_nature = bool(line.nature_of_the_part)

            _logger.info(f"\nLine {idx + 1} (ID: {line.id}):")
            _logger.info(f"  - vendor: {has_vendor} ({line.vendor_company_id.name if line.vendor_company_id else 'None'})")
            _logger.info(f"  - cost: {line.cost}")
            _logger.info(f"  - price: {line.price}")
            _logger.info(f"  - nature: {has_nature} ({line.nature_of_the_part or 'None'})")
            _logger.info(f"  - expected_delivery_date: {line.expected_delivery_date or 'EMPTY'}")

            # Expected Delivery is required when vendor, cost and price are present
            if has_vendor and has_cost and has_price and not has_delivery:
                missing_lines.append(line)
                _logger.warning(f"  >>> LINE MISSING EXPECTED DELIVERY! <<<")

            # If Expected Delivery provided, Nature of the Part must be provided as well
            if has_delivery and not has_nature:
                missing_nature_lines.append(line)
                _logger.warning(f"  >>> LINE MISSING NATURE OF THE PART! <<<")

        _logger.info(f"\nTotal missing lines: {len(missing_lines)}")
        _logger.info(f"Total lines missing nature: {len(missing_nature_lines)}")

        if missing_lines or missing_nature_lines:
            error_messages = []
            if missing_lines:
                error_messages.append(_('Please select Expected Delivery for each customer need line before sending the proposal.'))
            if missing_nature_lines:
                error_messages.append(_('Please fill Nature of the Part for each customer need line before sending the proposal.'))
            _logger.warning(f"VALIDATION FAILED: missing_delivery={len(missing_lines)}, missing_nature={len(missing_nature_lines)}")
            raise ValidationError('\n'.join(error_messages))

        _logger.info(f"=== PROPOSAL VALIDATION PASSED ===")

    def action_view_customer_cars(self):
        """Open customer cars view"""
        self.ensure_one()
        if not self.partner_id:
            return
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cars of %s') % self.partner_id.name,
            'res_model': 'customer.car',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.partner_id.id)],
            'context': {'default_partner_id': self.partner_id.id},
            'target': 'new',
        }

    # ==================== FINANCIAL COMPUTATIONS ====================

    @api.depends('customer_need_line_ids.price', 'customer_need_line_ids.cost', 'customer_need_line_ids.quantity', 'customer_need_line_ids.other_charges')
    def _compute_revenue_and_cost_from_lines(self):
        """Calculate total expected revenue and cost from customer needs"""
        for lead in self:
            total_price = sum((line.price or 0.0) * (line.quantity or 0.0) for line in lead.customer_need_line_ids)
            total_cost = sum((line.cost or 0.0) * (line.quantity or 0.0) for line in lead.customer_need_line_ids)
            total_other = sum((line.other_charges or 0.0) for line in lead.customer_need_line_ids)
            lead.expected_revenue = total_price
            lead.expected_cost = total_cost
            lead.total_other_charges = total_other

    @api.depends('expected_cost', 'expected_revenue', 'expected_revenue_after_discount', 'total_other_charges', 'custom_currency', 'exchange_rate')
    def _compute_total_cost_and_price_aed(self):
        """Compute lead totals in AED using the custom exchange rate."""
        for lead in self:
            if lead.custom_currency == 'USD' and lead.exchange_rate:
                lead.total_cost_aed = lead.expected_cost * lead.exchange_rate
                lead.total_price_aed = lead.expected_revenue * lead.exchange_rate
                lead.expected_revenue_after_discount_aed = lead.expected_revenue_after_discount * lead.exchange_rate
                lead.total_other_charges_aed = lead.total_other_charges * lead.exchange_rate
            else:
                lead.total_cost_aed = lead.expected_cost
                lead.total_price_aed = lead.expected_revenue
                lead.expected_revenue_after_discount_aed = lead.expected_revenue_after_discount
                lead.total_other_charges_aed = lead.total_other_charges 
                
    @api.depends('company_id')
    def _compute_aed_currency_id(self):
        aed_currency = self.env['res.currency'].search([('name', '=', 'AED')], limit=1)
        for lead in self:
            lead.aed_currency_id = aed_currency.id if aed_currency else lead.company_currency.id

    # ==================== CUSTOMER NEEDS & SEQUENCES ====================

    @api.depends('stage_id')
    def _compute_is_in_lost_stage(self):
        lost_stage = self.env['crm.stage'].search([('name', '=ilike', 'Lost')], limit=1)
        for lead in self:
            lead.is_in_lost_stage = bool(lost_stage and lead.stage_id.id == lost_stage.id)

    def _resequence_customer_needs(self):
        """Resequence all customer need lines"""
        for lead in self:
            current_sequence = 0
            sorted_lines = lead.customer_need_line_ids.sorted(key=lambda r: (r.sequence, r.id))
            for line in sorted_lines:
                current_sequence += 1
                line.sequence = current_sequence
            lead.last_need_sequence = current_sequence

    @api.depends('customer_need_line_ids.vendor_company_id')
    def _compute_first_vendor_details(self):
        """Compute first vendor from customer needs"""
        for lead in self:
            if lead.customer_need_line_ids and lead.customer_need_line_ids[0].vendor_company_id:
                lead.first_vendor_id = lead.customer_need_line_ids[0].vendor_company_id
            else:
                lead.first_vendor_id = False

    @api.depends('stage_id', 'type', 'customer_need_line_ids')
    def _compute_show_download_button(self):
        """Show download button in Vendor Sourcing stage with needs"""
        for lead in self:
            stage_name = lead.stage_id.name if lead.stage_id else ''
            lead.show_download_customer_needs_button = (
                lead.type == 'opportunity'
                and stage_name == 'Vendor Sourcing'
                and bool(lead.customer_need_line_ids)
            )

    @api.depends('customer_need_line_ids.vendor_company_id')
    def _compute_can_set_invoice(self):
        """Check if invoice can be set based on customer needs completion"""
        super()._compute_can_set_invoice()
        for lead in self:
            if lead.can_set_invoice:
                continue
            can_set = False
            if lead.customer_need_line_ids:
                for line in lead.customer_need_line_ids:
                    if (line.car_id and
                        line.spare_name_id and
                        line.epc and
                        line.reference and
                        line.quantity > 0 and
                        line.cost > 0 and
                        line.price > 0 and
                        line.nature_of_the_part and
                        line.vendor_company_id):
                        can_set = True
                        break
            lead.can_set_invoice = can_set

    # ==================== BUTTON VISIBILITY ====================

    @api.depends('stage_id')
    def _compute_show_stage_buttons(self):
        """Show Call buttons only in 'Waiting for Response' stage"""
        for lead in self:
            stage_name = lead.stage_id.name if lead.stage_id else ''
            lead.show_stage_buttons = (stage_name == 'Waiting for Response')

    @api.depends('stage_id', 'proposal_sent', 'call_1_done', 'call_2_done', 'call_3_done')
    def _compute_show_buttons(self):
        """Compute visibility of all buttons (Proposal, Resend, and Calls)"""
        for lead in self:
            stage_name = lead.stage_id.name if lead.stage_id else ''
            lead.show_proposal_button = (stage_name == 'Proposal Sent' and not lead.proposal_sent)
            lead.show_resend_button = (stage_name == 'Waiting for Response' and lead.proposal_sent)
            is_waiting_stage = (stage_name == 'Waiting for Response')
            lead.show_stage_buttons = is_waiting_stage
            lead.show_call_1_button = (is_waiting_stage and not lead.call_1_done)
            lead.show_recall_1_button = (is_waiting_stage and lead.call_1_done)
            lead.show_call_2_button = (is_waiting_stage and not lead.call_2_done)
            lead.show_recall_2_button = (is_waiting_stage and lead.call_2_done)
            lead.show_call_3_button = (is_waiting_stage and not lead.call_3_done)
            lead.show_recall_3_button = (is_waiting_stage and lead.call_3_done)

    # ==================== CALL ACTIONS ====================

    def action_call_1(self):
        """Toggle Call 1 state"""
        self.ensure_one()
        new_state = not self.call_1_done
        self.write({
            'call_1_done': new_state,
            'call_1_pressed_date': fields.Datetime.now() if new_state else False
        })
        _logger.info(f"Call 1 Toggled to {new_state} for {self.name}.")
        return True

    def action_call_2(self):
        """Toggle Call 2 state"""
        self.ensure_one()
        new_state = not self.call_2_done
        self.write({
            'call_2_done': new_state,
            'call_2_pressed_date': fields.Datetime.now() if new_state else False
        })
        _logger.info(f"Call 2 Toggled to {new_state} for {self.name}.")
        return True

    def action_call_3(self):
        """Toggle Call 3 state"""
        self.ensure_one()
        new_state = not self.call_3_done
        self.write({
            'call_3_done': new_state,
            'call_3_pressed_date': fields.Datetime.now() if new_state else False
        })
        _logger.info(f"Call 3 Toggled to {new_state} for {self.name}.")
        return True

    # ==================== PROPOSAL ACTIONS ====================

    def action_send_proposal(self):
        """Open proposal generation wizard"""
        self.ensure_one()
        _logger.info(f"\n=== ACTION SEND PROPOSAL CALLED for {self.name} ===")
        _logger.info(f"Current stage: {self.stage_id.name if self.stage_id else 'None'}")
        
        # Refresh to get latest data after any automatic stage transitions
        self.env.invalidate_all()
        self = self.browse(self.id)
        
        _logger.info(f"After refresh - Current stage: {self.stage_id.name if self.stage_id else 'None'}")
        _logger.info(f"Lines count: {len(self.customer_need_line_ids)}")
        
        self._check_customer_need_lines_for_proposal(stage_name='Proposal Sent')
        _logger.info(f"Validation passed, creating wizard...")
        
        default_lines = [(6, 0, self.customer_need_line_ids.ids)]
        wizard = self.env['crm.proposal.wizard'].create({
            'lead_id': self.id,
            'customer_name': self.partner_id.name if self.partner_id else (self.partner_name or self.name),
            'customer_phone': self.mobile or self.phone or '',
            'invoice_date': fields.Datetime.now(),
            'selected_line_ids': default_lines,
            'city': self.city,
            'state_id': self.state_id.id,
            'zip': self.zip,
            'country_id': self.country_id.id,
            'apply_vat_for_usd': False if self.custom_currency == 'USD' else True,
        })
        stage_name = 'Waiting for Response'
        next_stage = self.env['crm.stage'].search([('name', '=', stage_name)], limit=1)
        if next_stage:
            self.write({
                'stage_id': next_stage.id,
                'proposal_sent': True
            })
            _logger.info(f"Opportunity {self.name} moved to '{stage_name}' via Send Proposal button")
        return {
            'name': _('Generate Customer Proposal'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.proposal.wizard',
            'view_mode': 'form',
            'res_id': wizard.id,
            'target': 'new',
            'context': {
                'is_first_proposal': True if self.proposal_generated_count == 0 else False
            }
        }

    def action_open_customer_needs_download_wizard(self):
        """Open customer needs download wizard"""
        self.ensure_one()
        if not self.customer_need_line_ids:
            raise UserError(_('There are no customer needs to export for this opportunity.'))
        wizard = self.env['crm.customer.needs.download.wizard'].create({
            'lead_id': self.id,
        })
        return {
            'name': _('Download Customer Needs'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.customer.needs.download.wizard',
            'view_mode': 'form',
            'target': 'new',
            'res_id': wizard.id,
            'context': {'default_lead_id': self.id},
        }

    def action_open_resend_wizard(self):
        """Open resend proposal wizard"""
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
                'active_model': 'crm.lead'
            }
        }

    # ==================== STAGE MANAGEMENT ====================

    def action_set_won(self):
        """Mark opportunity as won"""
        won_stage = self.env['crm.stage'].search([('name', '=ilike', 'Won')], limit=1)
        if not won_stage:
            raise UserError(_("The stage named 'Won' could not be found. Please create it to use this button."))
        self.action_unarchive()
        self.write({
            'stage_id': won_stage.id,
            'probability': 100
        })
        return True

    def action_set_lost(self, **additional_values):
        """Mark opportunity as lost"""
        lost_stage = self.env['crm.stage'].search([('name', '=ilike', 'Lost')], limit=1)
        if not lost_stage:
            raise UserError(_("The stage named 'Lost' could not be found. Please create it to use this button."))
        vals_to_write = {
            'stage_id': lost_stage.id,
            'probability': 0,
            'active': True
        }
        if additional_values:
            vals_to_write.update(additional_values)
        return self.write(vals_to_write)

    # ==================== FORMATTING & DISPLAY ====================

    @api.depends('create_date')
    def _compute_formatted_create_date(self):
        """Format creation date as HH:MM:SS DD/MM/YYYY"""
        for lead in self:
            if lead.create_date:
                lead.formatted_create_date = lead.create_date.strftime('%H:%M:%S %d/%m/%Y')
            else:
                lead.formatted_create_date = False

    # ==================== SEARCH FILTERS ====================

    def _search_global(self, operator, value):
        """Global search across multiple fields"""
        if not value:
            return [('id', 'in', [])]
        search_value = value.strip()
        if not search_value:
            return [('id', 'in', [])]
        try:
            search_domains = [
                ('name', operator, search_value),
                ('partner_id.name', operator, search_value),
                ('partner_name', operator, search_value),
                ('phone', operator, search_value),
                ('mobile', operator, search_value),
                ('email_from', operator, search_value),
                ('car_vin_display', operator, search_value),
                ('selected_customer_car_id.vin', operator, search_value),
                ('selected_customer_car_id.brand_id.name', operator, search_value),
                ('selected_customer_car_id.model_id.name', operator, search_value),
                ('customer_need_line_ids.reference', operator, search_value),
                ('customer_need_line_ids.epc', operator, search_value),
                ('customer_need_line_ids.spare_name_id.name', operator, search_value),
                ('customer_need_line_ids.car_id.name', operator, search_value),
                ('customer_need_line_ids.car_id.vin', operator, search_value),
                ('customer_need_line_ids.nature_of_the_part', operator, search_value),
                ('customer_need_line_ids.vendor_company_id.company_name', operator, search_value),
                ('customer_need_line_ids.vendor_company_id.name', operator, search_value),
                ('customer_need_line_ids.vendor_company_id.vendor_type', operator, search_value),
                ('customer_need_line_ids.vendor_company_id.complete_name', operator, search_value),
                ('street', operator, search_value),
                ('city', operator, search_value),
            ]
            clean_phone = re.sub(r'[^0-9+]', '', search_value)
            if clean_phone and clean_phone != search_value:
                search_domains.append(('phone', operator, clean_phone))
                search_domains.append(('mobile', operator, clean_phone))
            domain = []
            if len(search_domains) > 1:
                domain.extend(['|'] * (len(search_domains) - 1))
            domain.extend(search_domains)
            return domain
        except Exception as e:
            _logger.error("Error in CRM global search: %s", str(e))
            return [('id', 'in', [])]

    def _search_date_from(self, operator, value):
        """Search filter for date from"""
        if value:
            return [('create_date', '>=', value)]
        return []

    def _search_date_to(self, operator, value):
        """Search filter for date to"""
        if value:
            end_date = fields.Date.from_string(value) + timedelta(days=1)
            return [('create_date', '<', end_date)]
        return []

    # ==================== CRON JOBS & BATCH OPERATIONS ====================

    @api.model
    def _cron_check_stage_timers(self):

        start = time.time()
        #_logger.info("=== CRON START ===")
        """Cron job to check stage timers and update card colors (batch processing with _read_group)"""
        now = fields.Datetime.now()
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        excluded_stages = self.env['crm.stage'].search([('name', 'in', excluded_stage_names)])
        
        stage_groups = self.env['crm.lead']._read_group(
            domain=[
                ('type', '=', 'opportunity'),
                ('stage_id', 'not in', excluded_stages.ids),
                ('stage_entry_date', '!=', False)
            ],
            groupby=['stage_id'],
            aggregates=['__count']
        )
        
        total_count = sum(count for _, count in stage_groups)
        #_logger.info(f"=== CRON JOB STARTED: Checking {total_count} opportunities across {len(list(stage_groups))} stages ===")
        
        opps_to_mark_overdue = self.env['crm.lead']
        
        for stage, count in stage_groups:
            stage_group_opps = self.search([
                ('type', '=', 'opportunity'),
                ('stage_id', '=', stage.id if stage else False),
                ('stage_entry_date', '!=', False)
            ])
            
            _logger.info(f"Processing {count} opportunities in stage '{stage.name if stage else 'Unknown'}'")
            
            for opp in stage_group_opps:
                opp._compute_card_color_state()
                opp._compute_vendor_reminder_buttons()
                
                stage_config = self.env['crm.stage.config'].get_config_for_stage(opp.stage_id.id)
                is_opp_overdue = False
                
                if stage_config and stage_config.enable_timer and stage_config.show_warning:
                    reference_date, time_limit = opp._get_stage_time_tracking_info()
                    if reference_date and time_limit:
                        time_in_stage = now - reference_date
                        if time_in_stage >= time_limit:
                            is_opp_overdue = True
                            _logger.info(f"Marking {opp.name} as OVERDUE in stage {opp.stage_id.name} (configurable limit)")
                else:
                    stage_name = opp.stage_id.name if opp.stage_id else ''
                    time_in_stage = now - opp.stage_entry_date
                    
                    if stage_name == 'New Lead' and time_in_stage >= timedelta(days=1):
                        is_opp_overdue = True
                        _logger.info(f"Marking {opp.name} as OVERDUE in stage {stage_name} (1 day)")
                    elif stage_name == 'Needs Identification' and time_in_stage >= timedelta(days=2):
                        is_opp_overdue = True
                        _logger.info(f"Marking {opp.name} as OVERDUE in stage {stage_name} (2 days)")
                    elif stage_name == 'Vendor Sourcing' and time_in_stage >= timedelta(days=1):
                        is_opp_overdue = True
                        _logger.info(f"Marking {opp.name} as OVERDUE in stage {stage_name} (1 day)")
                    elif stage_name == 'Proposal Sent' and time_in_stage >= timedelta(days=1):
                        is_opp_overdue = True
                        _logger.info(f"Marking {opp.name} as OVERDUE in stage {stage_name} (1 day)")
                    elif stage_name == 'Waiting for Response':
                        if not opp.call_1_done:
                            time_since_entry = now - opp.stage_entry_date
                            if time_since_entry >= timedelta(days=1):
                                is_opp_overdue = True
                                _logger.info(f"Marking {opp.name} as OVERDUE (Step 0: 1 day in stage, Call 1 not pressed)")
                        elif opp.call_1_done and not opp.call_2_done:
                            if opp.call_1_pressed_date:
                                time_since_call_1 = now - opp.call_1_pressed_date
                                if time_since_call_1 >= timedelta(days=1):
                                    is_opp_overdue = True
                                    _logger.info(f"Marking {opp.name} as OVERDUE (Step 1: 1 day after Call 1, Call 2 not pressed)")
                            else:
                                opp.write({'call_1_pressed_date': now})
                        elif opp.call_1_done and opp.call_2_done and not opp.call_3_done:
                            if opp.call_2_pressed_date:
                                time_since_call_2 = now - opp.call_2_pressed_date
                                if time_since_call_2 >= timedelta(days=2):
                                    is_opp_overdue = True
                                    _logger.info(f"Marking {opp.name} as OVERDUE (Step 2: 2 days after Call 2, Call 3 not pressed)")
                            else:
                                opp.write({'call_2_pressed_date': now})
                        elif opp.call_1_done and opp.call_2_done and opp.call_3_done:
                            if opp.call_3_pressed_date:
                                time_since_call_3 = now - opp.call_3_pressed_date
                                if time_since_call_3 >= timedelta(days=3):
                                    is_opp_overdue = True
                                    _logger.info(f"Marking {opp.name} as OVERDUE (Step 3: 3 days after Call 3, no final action)")
                            else:
                                opp.write({'call_3_pressed_date': now})
                
                if is_opp_overdue and not opp.is_overdue:
                    opps_to_mark_overdue |= opp
        
        if opps_to_mark_overdue:
            opps_to_mark_overdue.write({'is_overdue': True})
        
        elapsed = time.time() - start
        #_logger.info(f"=== CRON JOB COMPLETED NEW VERSION: Processed opportunities grouped by stage, marked {len(opps_to_mark_overdue)} as overdue all in {elapsed:.2f}s ===")

    def action_initialize_stage_timers(self):
        """Initialize stage_entry_date for existing opportunities"""
        opportunities = self.search([
            ('type', '=', 'opportunity'),
            ('stage_entry_date', '=', False),
        ])
        for opp in opportunities:
            opp.stage_entry_date = opp.create_date or fields.Datetime.now()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Stage Timers Initialized'),
                'message': _('Stage entry date has been set for %s opportunities.') % len(opportunities),
                'type': 'success',
                'sticky': False,
            }
        }

    @api.model
    def _cron_check_stale_opportunities(self):
        """Check for stale opportunities"""
        three_days_ago = fields.Datetime.now() - timedelta(hours=8)
        excluded_stage_names = ['WON', 'Won', 'Lost', 'LOST']
        excluded_stages = self.env['crm.stage'].search([('name', 'in', excluded_stage_names)])
        domain = [
            ('type', '=', 'opportunity'),
            ('stage_entry_date', '<=', three_days_ago),
            ('stage_id', 'not in', excluded_stages.ids)
        ]
        stale_opportunities = self.search(domain)
        for opp in stale_opportunities:
            _logger.info(f"Notification sent for stale opportunity {opp.name} (ID: {opp.id})")



    @api.model
    def _cron_update_card_colors(self):
        """Cron job to update card colors hourly"""
        opportunities = self.search([
            ('type', '=', 'opportunity'),
            ('stage_id.name', 'not in', ['Won', 'Lost', 'WON', 'LOST'])
        ])
        _logger.info(f"CRON: Updating card colors for {len(opportunities)} opportunities")
        for opp in opportunities:
            opp._compute_card_color_state()
        _logger.info("CRON: Card colors update completed")

    @api.model
    def _cron_refresh_kanban_colors(self):
        """Cron job to refresh kanban colors every 2 minutes"""
        opportunities = self.search([
            ('type', '=', 'opportunity'),
            ('stage_id.name', 'not in', ['Won', 'Lost', 'WON', 'LOST'])
        ])
        _logger.info(f"CRON: Refreshing card colors for {len(opportunities)} opportunities")
        for opp in opportunities:
            opp._compute_card_color_state()
        _logger.info("CRON: Card colors refresh completed")

    def action_refresh_card_colors(self):
        """Manually refresh card colors for all opportunities"""
        opportunities = self.search([('type', '=', 'opportunity')])
        count = 0
        for opp in opportunities:
            opp._compute_card_color_state()
            count += 1
        _logger.info(f"Manually refreshed card colors for {count} opportunities")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Card Colors Refreshed',
                'message': f'Successfully updated colors for {count} opportunities',
                'type': 'success',
                'sticky': False,
            }
        }

    def action_update_database_colors(self):
        """Force update all color states in database"""
        opportunities = self.search([('type', '=', 'opportunity')])
        _logger.info("=== FORCING DATABASE COLOR UPDATE ===")
        updated_count = 0
        for opp in opportunities:
            old_state = opp.card_color_state
            opp._compute_card_color_state()
            if opp.card_color_state != old_state:
                updated_count += 1
                _logger.info(f"Database: {opp.name} -> {opp.card_color_state}")
        self.env.cr.commit()
        _logger.info(f"Database: Updated {updated_count} opportunities")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Database Colors Updated',
                'message': f'Updated {updated_count} opportunities in database. Please refresh page.',
                'type': 'success',
                'sticky': True,
            }
        }

    @api.model
    def force_update_all_colors(self):
        """Force update colors for ALL opportunities"""
        _logger.info("Starting FORCE color update for all opportunities...")
        excluded_stages = self.env['crm.stage'].search([
            ('name', 'in', ['Won', 'Lost', 'WON', 'LOST'])
        ])
        all_opportunities = self.search([
            ('type', '=', 'opportunity'),
            ('stage_id', 'not in', excluded_stages.ids)
        ])
        _logger.info(f"Found {len(all_opportunities)} opportunities to update")
        updated_count = 0
        for opp in all_opportunities:
            old_color = opp.card_color_state
            opp.invalidate_recordset(['card_color_state'])
            opp._compute_card_color_state()
            if opp.card_color_state != old_color:
                updated_count += 1
                _logger.info(f"Updated {opp.name}: {old_color or 'None'} -> {opp.card_color_state}")
        self.env.cr.commit()
        _logger.info(f"Force update completed: {updated_count}/{len(all_opportunities)} opportunities updated")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Color Update Complete',
                'message': f'Updated {updated_count} out of {len(all_opportunities)} opportunities. Please refresh (F5).',
                'type': 'success',
                'sticky': True,
            }
        }

    def action_fix_duplicates(self):
        """Fix duplicate opportunity names and update sequence"""
        _logger.info(f"Starting duplicate fix action for {len(self)} leads.")
        log_messages = []
        try:
            sequence = self.env['ir.sequence'].search([('code', '=', 'crm.lead.opportunity')], limit=1)
            if not sequence:
                raise UserError("Fatal Error: Sequence with code 'crm.lead.opportunity' not found.")
            self.env.cr.execute("SELECT name FROM crm_lead WHERE name ~ '^[0-9]+")
            all_numbers = [int(n[0]) for n in self.env.cr.fetchall() if n[0].isdigit()]
            if all_numbers:
                max_number = max(all_numbers)
                next_number = max_number + 1
                sequence.write({'number_next': next_number})
                log_messages.append(f"Log: Sequence counter updated. Next number starts from {next_number}.")
        except Exception as e:
            raise UserError(f"An error occurred during sequence synchronization: {e}")
        
        leads_to_check = self
        renamed_count = 0
        for lead_name in leads_to_check.mapped('name'):
            duplicated_leads = self.env['crm.lead'].search([('name', '=', lead_name)], order='id asc')
            if len(duplicated_leads) > 1:
                leads_to_rename = duplicated_leads[1:]
                for lead in leads_to_rename:
                    if lead in leads_to_check:
                        old_name = lead.name
                        new_name = self.env['ir.sequence'].next_by_code('crm.lead.opportunity')
                        if new_name:
                            lead.write({'name': new_name})
                            renamed_count += 1
                            log_messages.append(f"FIXED: Opp. (ID: {lead.id}) renamed from {old_name} to {new_name}.")
                            _logger.info(f"Renamed lead ID {lead.id} from {old_name} to {new_name}.")
        
        if renamed_count > 0:
            title = f"Success! {renamed_count} duplicates fixed."
            message_type = 'success'
        else:
            title = "No duplicates found."
            message_type = 'info'
        
        final_message = "\n".join(log_messages)
        final_message += "\n\nIMPORTANT: Please refresh the page (Ctrl+F5) to see the changes."
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': final_message,
                'sticky': True,
                'type': message_type,
            }
        }

    def action_update_mobile_country(self):
        """Manually trigger mobile country detection for selected records"""
        _logger.info(f"Starting manual mobile country update for {len(self)} leads...")
        updated_count = 0
        for lead in self:
            try:
                old_country_id = lead.mobile_country_id.id
                lead._onchange_mobile_detect_country()
                if lead.mobile_country_id.id != old_country_id:
                    updated_count += 1
                    _logger.info(f"Updated country for lead {lead.name} (ID: {lead.id}) to {lead.mobile_country_id.name}")
            except Exception as e:
                _logger.error(f"Failed to update mobile country for lead {lead.id}: {str(e)}")
        
        _logger.info(f"Finished manual mobile country update. {updated_count} records were updated.")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Mobile Country Update Completed',
                'message': f'Checked {len(self)} records and updated the country for {updated_count} records.',
                'type': 'success',
                'sticky': False,
            }
        }

    # ==================== SEARCH_READ OVERRIDES ====================

    def _update_result_with_colors(self, result, fields=None):
        """Helper to update result with computed color values"""
        if not result:
            return
        
        record_ids = [r['id'] for r in result]
        if not record_ids:
            return

        needs_colors = fields is None or any(
            f in ['is_overdue', 'card_color_state', 'card_color_code', 'custom_colors_json']
            for f in (fields or [])
        )
        if not needs_colors:
            return
        
        records = self.browse(record_ids)
        opportunities = records.filtered(lambda r: r.type == 'opportunity')
        if not opportunities:
            return
        
        needs_stored_fields = fields is None or any(f in ['is_overdue', 'card_color_state'] for f in (fields or []))
        if needs_stored_fields:
            opportunities._compute_is_overdue()
            opportunities._compute_card_color_state()
        
        needs_non_stored = fields is None or any(f in ['card_color_code', 'custom_colors_json'] for f in (fields or []))
        if needs_non_stored:
            opportunities.invalidate_recordset(['card_color_code', 'custom_colors_json'])
            opportunities._compute_card_color_code()
            opportunities._compute_custom_colors_json()
        
        opp_dict = {opp.id: opp for opp in opportunities}
        default_json = '{"yellow":"#FFC107","orange":"#FF9800","red":"#F44336","yellow_threshold":50.0,"orange_threshold":75.0,"red_threshold":100.0}'
        
        for record in result:
            opp = opp_dict.get(record['id'])
            if not opp:
                continue
            
            if fields is None or 'is_overdue' in fields:
                record['is_overdue'] = opp.is_overdue
            if fields is None or 'card_color_state' in fields:
                record['card_color_state'] = opp.card_color_state or False
            if fields is None or 'card_color_code' in fields:
                record['card_color_code'] = opp.card_color_code or ''
            if fields is None or 'custom_colors_json' in fields:
                record['custom_colors_json'] = opp.custom_colors_json or default_json

    @api.model
    def search_read(self, domain=None, fields=None, offset=0, limit=None, order=None):
        """Override search_read to force color computation"""
        result = super(CRMLead, self).search_read(domain, fields, offset, limit, order)
        self._update_result_with_colors(result, fields)
        return result

    @api.model
    @api.readonly
    def web_search_read(self, domain, specification, offset=0, limit=None, order=None, count_limit=None):
        """Override web_search_read for Kanban view color computation"""
        if specification is not None:
            specification = specification.copy()
            if 'card_color_code' not in specification:
                specification['card_color_code'] = {}
            if 'custom_colors_json' not in specification:
                specification['custom_colors_json'] = {}
        
        result = super(CRMLead, self).web_search_read(domain, specification, offset, limit, order, count_limit)
        if isinstance(result, dict) and 'records' in result:
            fields_list = list(specification.keys()) if specification else None
            self._update_result_with_colors(result['records'], fields_list)
        return result
    
    # ==================== END OF FILE ====================