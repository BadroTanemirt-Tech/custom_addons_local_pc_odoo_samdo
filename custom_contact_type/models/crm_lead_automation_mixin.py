from odoo import models, fields, api, _
import logging

from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class CRMLeadAutomationMixin(models.AbstractModel):
    """Stage automation and transitions for CRM leads"""
    _name = 'crm.lead.automation.mixin'
    _description = 'CRM Lead Automation Mixin'

    # ==================== STAGE AUTOMATION ====================

    def _get_stage_by_name(self, stage_name):
        """Get stage by name"""
        return self.env['crm.stage'].search([('name', '=', stage_name)], limit=1)

    def _check_and_move_stage(self):
        """Check conditions and move stage if needed"""
        self.ensure_one()
        if not self.stage_id:
            return
        
        max_loops = 10
        for _ in range(max_loops):
            current_stage_id = self.stage_id.id
            current_stage_name = self.stage_id.name
            
            stage_config = self.env['crm.stage.config'].get_config_for_stage(current_stage_id)
            next_stage = False
            
            if stage_config and stage_config.enable_auto_transition:
                if stage_config.check_transition_condition(self):
                    next_stage = stage_config.target_stage_id
            else:
                # Fallback to hardcoded logic
                if current_stage_name == 'New Lead':
                    if self.customer_need_line_ids:
                        next_stage = self._get_stage_by_name('Needs Identification')
                elif current_stage_name == 'Needs Identification':
                    if self._check_needs_identification_complete():
                        next_stage = self._get_stage_by_name('Vendor Sourcing')
                elif current_stage_name == 'Vendor Sourcing':
                    if self._check_vendor_sourcing_complete():
                        next_stage = self._get_stage_by_name('Proposal Sent')
                else:
                    break
            
            if next_stage and next_stage.id != current_stage_id:
                self.with_context(skip_expected_delivery_check=True).write({'stage_id': next_stage.id})
                _logger.info(f"Opportunity {self.name} auto-moved from {current_stage_name} to {next_stage.name}")
            else:
                break
        else:
            _logger.warning(f"Opportunity {self.name} stage automation hit max_loops. Possible infinite loop detected.")

    def _check_needs_identification_complete(self):
        """Check if needs identification is complete"""
        if not self.customer_need_line_ids:
            return False
        for line in self.customer_need_line_ids:
            if not (line.spare_name_id and line.epc and line.reference):
                return False
        return True

    def _check_vendor_sourcing_complete(self):
        """Check if vendor sourcing is complete"""
        if not self.customer_need_line_ids:
            return False
        for line in self.customer_need_line_ids:
            if not (line.cost and line.price and line.nature_of_the_part and line.vendor_company_id):
                return False
        return True

    def action_open_customer_needs_ai_import_wizard(self):
        """Open the AI-powered import wizard for customer needs"""
        self.ensure_one()
        if not self.partner_id:
            raise UserError(_('Please select a customer first before importing needs.'))
        
        # Check if customer has cars
        customer_cars = self.env['customer.car'].search([
            ('partner_id', '=', self.partner_id.id)
        ])
        if not customer_cars:
            raise UserError(_('No cars found for this customer. Please add cars to the customer first.'))
        
        wizard = self.env['crm.customer.needs.ai.import.wizard'].create({
            'lead_id': self.id,
        })
        return {
            'name': _('Import AI Needs'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.customer.needs.ai.import.wizard',
            'view_mode': 'form',
            'target': 'new',
            'res_id': wizard.id,
            'context': {'default_lead_id': self.id},
        }

    def action_open_customer_needs_import_wizard(self):
        """Open the standard import wizard for customer needs"""
        self.ensure_one()
        return {
            'name': _('Import Customer Needs'),
            'type': 'ir.actions.act_window',
            'res_model': 'crm.customer.needs.import.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_lead_id': self.id},
        }

    @api.model
    def action_run_stage_automation(self):
        """Server action to recalculate stages for all open opportunities"""
        _logger.info("Starting 'action_run_stage_automation' server action...")

        excluded_stages = self.env['crm.stage'].search([
            '|', ('is_won', '=', True),
            ('name', 'in', ['Lost', 'LOST', 'Waiting for Response'])
        ])
        excluded_stage_ids = excluded_stages.ids
        all_open_opps = self.env['crm.lead'].search([
            ('type', '=', 'opportunity'),
            ('stage_id', 'not in', excluded_stage_ids)
        ])

        if not all_open_opps:
            message = _('No open opportunities were found to check.')
            title = _('No Action Needed')
            msg_type = 'info'
        else:
            _logger.info(f"Found {len(all_open_opps)} opportunities to check...")
            max_loops = 5
            total_moved = 0
            for i in range(max_loops):
                moved_in_this_pass = 0
                opps_in_play = all_open_opps.filtered(
                    lambda o: o.exists() and o.stage_id.id not in excluded_stage_ids
                )
                if not opps_in_play:
                    _logger.info("Loop finished: All opportunities are in a final stage.")
                    break
                for opp in opps_in_play:
                    old_stage_id = opp.stage_id.id
                    opp._check_and_move_stage()
                    if opp.stage_id.id != old_stage_id:
                        moved_in_this_pass += 1

                total_moved += moved_in_this_pass
                _logger.info(f"Automation Pass {i+1}: Moved {moved_in_this_pass} opportunities.")
                if moved_in_this_pass == 0:
                    _logger.info("Loop finished: No more moves in this pass.")
                    break
            message = _('Checked %s opportunities and performed %s stage moves.') % (len(all_open_opps), total_moved)
            title = _('Automation Complete')
            msg_type = 'success'
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': title,
                'message': message,
                'type': msg_type,
                'sticky': False,
            }
        }
