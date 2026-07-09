from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError
from datetime import timedelta
import logging
import time

_logger = logging.getLogger(__name__)


class CrmStageConfig(models.Model):
    _name = 'crm.stage.config'
    _description = 'CRM Stage Configuration'
    _order = 'sequence, id'

    name = fields.Char(string='Configuration Name', required=True, help="Internal name for this configuration")
    stage_id = fields.Many2one('crm.stage', string='Stage', required=True, ondelete='cascade', 
                                index=True, help="The CRM stage this configuration applies to")
    sequence = fields.Integer(string='Sequence', related='stage_id.sequence', store=True, readonly=True)
    active = fields.Boolean(string='Active', default=True, help="Uncheck to disable this configuration")
    
    # Time Settings (in HH:MM:SS format)
    time_limit_hours = fields.Integer(string='Hours', default=0, required=True,
                                      help="Hours component of time limit. For 24 hours, use 0 hours and set days field, or use custom calculation")
    time_limit_minutes = fields.Integer(string='Minutes', default=0, required=True,
                                        help="Minutes component of time limit (0-59)")
    time_limit_seconds = fields.Integer(string='Seconds', default=0, required=True,
                                         help="Seconds component of time limit (0-59)")
    time_limit_total_seconds = fields.Integer(string='Total Seconds', compute='_compute_time_limit_total_seconds', 
                                             store=True, readonly=True,
                                             help="Total time limit in seconds (calculated)")
    
    # Legacy field for backward compatibility
    time_limit_days = fields.Float(string='Time Limit (Days)', compute='_compute_time_limit_days',
                                   inverse='_inverse_time_limit_days', store=True,
                                   help="Time limit in days (for backward compatibility)")
    
    # Color Thresholds
    yellow_threshold = fields.Float(string='First Color Threshold (%)', default=50.0, required=True,
                                    help="Percentage of time elapsed to show yellow color (0-50%)")
    orange_threshold = fields.Float(string='Second Color Threshold (%)', default=75.0, required=True,
                                    help="Percentage of time elapsed to show orange color (50-75%)")
    red_threshold = fields.Float(string='Third Color Threshold (%)', default=100.0, required=True,
                                 help="Percentage of time elapsed to show red color (75-100%)")
    
    # Custom Colors
    yellow_color = fields.Char(string='First Color', default='#FFC107',
                               help="Hex color code for yellow state (e.g., #FFC107). Default: #FFC107")
    orange_color = fields.Char(string='Second Color', default='#FF9800',
                               help="Hex color code for orange state (e.g., #FF9800). Default: #FF9800")
    red_color = fields.Char(string='Third Color', default='#F44336',
                            help="Hex color code for red state (e.g., #F44336). Default: #F44336")
    
    # Timer Control
    enable_timer = fields.Boolean(string='Enable Timer', default=True,
                                 help="Enable timer tracking for this stage")
    show_warning = fields.Boolean(string='Show Warning', default=True,
                                  help="Show warning when time limit is exceeded")
    
    # Auto-Transition Rules
    enable_auto_transition = fields.Boolean(string='Enable Auto Transition', default=False,
                                            help="Enable automatic stage transition based on conditions")
    target_stage_id = fields.Many2one('crm.stage', string='Target Stage',
                                     help="Stage to transition to when conditions are met")
    
    # Transition Conditions (based on Customer Need) - Simplified UI
    # Basic conditions
    require_has_needs = fields.Boolean(string='Require: Has Customer Needs', default=False,
                                       help="Transition when opportunity has at least one customer need line")
    
    # Customer Need fields requirements
    require_spare_name = fields.Boolean(string='Require: Spare Name', default=False,
                                        help="All needs must have spare name filled")
    require_epc = fields.Boolean(string='Require: EPC', default=False,
                                  help="All needs must have EPC filled")
    require_reference = fields.Boolean(string='Require: Reference', default=False,
                                       help="All needs must have reference filled")
    
    # Vendor/Pricing requirements
    require_cost = fields.Boolean(string='Require: Cost', default=False,
                                 help="All needs must have cost filled")
    require_price = fields.Boolean(string='Require: Price', default=False,
                                   help="All needs must have price filled")
    require_nature_of_part = fields.Boolean(string='Require: Nature of Part', default=False,
                                            help="All needs must have nature of part selected")
    require_vendor = fields.Boolean(string='Require: Vendor', default=False,
                                   help="All needs must have vendor/company selected")
    
    # Quantity requirement
    require_quantity = fields.Boolean(string='Require: Quantity > 0', default=False,
                                      help="All needs must have quantity greater than 0")
    
    # Advanced: Custom condition (for power users)
    use_custom_condition = fields.Boolean(string='Use Custom Condition', default=False,
                                          help="Enable custom domain expression")
    custom_condition_domain = fields.Char(string='Custom Domain',
                                          help="Python expression that returns a domain list. Use 'lead' to reference the opportunity. Example: [('customer_need_line_ids', '!=', False)]")
    
    # Special settings for "Waiting for Response" stage
    is_waiting_response = fields.Boolean(string='Is Waiting for Response Stage', compute='_compute_is_waiting_response', store=True)
    call_1_time_limit_days = fields.Float(string='Call 1 Time Limit (Days)', default=1.0,
                                           help="Time limit after stage entry (before Call 1)")
    call_2_time_limit_days = fields.Float(string='Call 2 Time Limit (Days)', default=1.0,
                                           help="Time limit after Call 1 (before Call 2)")
    call_3_time_limit_days = fields.Float(string='Call 3 Time Limit (Days)', default=2.0,
                                           help="Time limit after Call 2 (before Call 3)")
    final_time_limit_days = fields.Float(string='Final Time Limit (Days)', default=3.0,
                                         help="Time limit after Call 3")
    
    # Description
    description = fields.Text(string='Description', help="Additional notes about this stage configuration")
    
    @api.depends('stage_id')
    def _compute_is_waiting_response(self):
        for config in self:
            config.is_waiting_response = config.stage_id.name == 'Waiting for Response' if config.stage_id else False
    
    @api.depends('time_limit_hours', 'time_limit_minutes', 'time_limit_seconds')
    def _compute_time_limit_total_seconds(self):
        """Calculate total seconds from hours, minutes, and seconds"""
        for config in self:
            total = (config.time_limit_hours * 3600) + (config.time_limit_minutes * 60) + config.time_limit_seconds
            config.time_limit_total_seconds = total
    
    @api.depends('time_limit_total_seconds')
    def _compute_time_limit_days(self):
        """Calculate days from total seconds (for backward compatibility)"""
        for config in self:
            if config.time_limit_total_seconds:
                config.time_limit_days = config.time_limit_total_seconds / 86400.0
            else:
                config.time_limit_days = 0.0
    
    def _inverse_time_limit_days(self):
        """Convert days to hours, minutes, seconds"""
        for config in self:
            if config.time_limit_days:
                total_seconds = int(config.time_limit_days * 86400)
                config.time_limit_hours = total_seconds // 3600
                remaining = total_seconds % 3600
                config.time_limit_minutes = remaining // 60
                config.time_limit_seconds = remaining % 60
            else:
                config.time_limit_hours = 0
                config.time_limit_minutes = 0
                config.time_limit_seconds = 0
    
    @api.constrains('yellow_threshold', 'orange_threshold', 'red_threshold')
    def _check_thresholds(self):
        for config in self:
            if not (0 <= config.yellow_threshold <= 100):
                raise ValidationError(_("Yellow threshold must be between 0 and 100"))
            if not (0 <= config.orange_threshold <= 100):
                raise ValidationError(_("Orange threshold must be between 0 and 100"))
            if not (0 <= config.red_threshold <= 100):
                raise ValidationError(_("Red threshold must be between 0 and 100"))
            if config.yellow_threshold >= config.orange_threshold:
                raise ValidationError(_("Yellow threshold must be less than Orange threshold"))
            if config.orange_threshold >= config.red_threshold:
                raise ValidationError(_("Orange threshold must be less than Red threshold"))
    
    @api.constrains('time_limit_hours', 'time_limit_minutes', 'time_limit_seconds')
    def _check_time_limit_values(self):
        """Validate time limit values are in valid ranges"""
        for config in self:
            if config.time_limit_hours < 0:
                raise ValidationError(_("Hours must be 0 or greater"))
            if config.time_limit_minutes < 0 or config.time_limit_minutes > 59:
                raise ValidationError(_("Minutes must be between 0 and 59"))
            if config.time_limit_seconds < 0 or config.time_limit_seconds > 59:
                raise ValidationError(_("Seconds must be between 0 and 59"))
    
    @api.constrains('enable_auto_transition', 'target_stage_id')
    def _check_auto_transition(self):
        for config in self:
            if config.enable_auto_transition:
                if not config.target_stage_id:
                    raise ValidationError(_("Target stage is required when auto transition is enabled"))
                if config.target_stage_id == config.stage_id:
                    raise ValidationError(_("Target stage cannot be the same as the current stage"))
                # Check that at least one condition is selected
                has_condition = (
                    config.require_has_needs or
                    config.require_spare_name or config.require_epc or config.require_reference or
                    config.require_cost or config.require_price or config.require_nature_of_part or config.require_vendor or
                    config.require_quantity or
                    config.use_custom_condition
                )
                if not has_condition:
                    raise ValidationError(_("At least one transition condition must be selected"))
    
    @api.model
    def get_config_for_stage(self, stage_id):
        """Get active configuration for a given stage"""
        if not stage_id:
            return False
        config = self.search([
            ('stage_id', '=', stage_id),
            ('active', '=', True)
        ], limit=1)
        return config if config else False
    
    def get_time_limit(self, lead=None):
        """
        Get time limit for this stage configuration.
        For 'Waiting for Response' stage, returns different limits based on call status.
        Returns timedelta object.
        """
        if not self.enable_timer:
            return False
        
        if self.is_waiting_response and lead:
            # For Waiting for Response, still use days (can be converted later)
            if not lead.call_1_done:
                return timedelta(days=self.call_1_time_limit_days)
            elif lead.call_1_done and not lead.call_2_done:
                return timedelta(days=self.call_2_time_limit_days)
            elif lead.call_1_done and lead.call_2_done and not lead.call_3_done:
                return timedelta(days=self.call_3_time_limit_days)
            elif lead.call_1_done and lead.call_2_done and lead.call_3_done:
                return timedelta(days=self.final_time_limit_days)
        
        # Always calculate from hours, minutes, seconds to ensure accuracy
        total_seconds = (self.time_limit_hours * 3600) + (self.time_limit_minutes * 60) + self.time_limit_seconds
        
        if total_seconds > 0:
            return timedelta(seconds=total_seconds)
        
        # If total_seconds is 0, check if time_limit_total_seconds is set
        if self.time_limit_total_seconds and self.time_limit_total_seconds > 0:
            return timedelta(seconds=self.time_limit_total_seconds)
        
        _logger.warning(f"⚠️ No valid time limit for stage {self.stage_id.name if self.stage_id else 'Unknown'}: hours={self.time_limit_hours}, minutes={self.time_limit_minutes}, seconds={self.time_limit_seconds}, total_seconds={total_seconds}")
        return False
    
    def get_color_state(self, time_percentage):
        """
        Determine color state based on time percentage and thresholds.
        Returns: 'yellow', 'orange', 'red', or False
        Logic:
        - 0% to yellow_threshold (e.g., 50%): yellow (warning starts)
        - yellow_threshold to orange_threshold (e.g., 50% to 75%): orange (more urgent)
        - orange_threshold to red_threshold (e.g., 75% to 100%): red (very urgent - before overdue)
        - >= red_threshold (100%): red (overdue - handled by is_overdue flag)
        
        Example with 60 seconds total time:
        - yellow_threshold = 50%: 0-30 seconds (30s) → yellow
        - orange_threshold = 75%: 30-45 seconds (15s) → orange
        - red_threshold = 100%: 45-60 seconds (15s) → red
        """
        if not self.enable_timer:
            return False
        
        # If percentage is 0 or negative, no color
        if time_percentage <= 0:
            return False
        
        # Red: >= orange_threshold (e.g., 75%) but < red_threshold (100%)
        # When >= red_threshold (100%), it's overdue (handled by is_overdue flag)
        if time_percentage >= self.orange_threshold:
            return 'red'
        # Orange: >= yellow_threshold (e.g., 50%) but < orange_threshold (e.g., 75%)
        elif time_percentage >= self.yellow_threshold:
            return 'orange'
        else:
            # Percentage > 0 but < yellow_threshold (e.g., 50%): show yellow as early warning
            return 'yellow'
    
    def get_color_code(self, color_state):
        """
        Get the hex color code for a given color state.
        Returns the custom color if set, otherwise default colors.
        """
        if color_state == 'yellow':
            return self.yellow_color or '#FFC107'
        elif color_state == 'orange':
            return self.orange_color or '#FF9800'
        elif color_state == 'red':
            return self.red_color or '#F44336'
        return None
    
    @api.constrains('yellow_color', 'orange_color', 'red_color')
    def _check_color_format(self):
        """Validate that color codes are in hex format"""
        import re
        hex_color_pattern = re.compile(r'^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$')
        for config in self:
            for color_field, color_value in [
                ('yellow_color', config.yellow_color),
                ('orange_color', config.orange_color),
                ('red_color', config.red_color)
            ]:
                if color_value and not hex_color_pattern.match(color_value):
                    raise ValidationError(_("Color code for %s must be in hex format (e.g., #FFC107 or #FFF)") % color_field)
    
    def check_transition_condition(self, lead):
        """
        Check if transition condition is met for the given lead.
        Returns True if all selected conditions are met, False otherwise.
        Uses the simplified checkbox-based conditions.
        """
        if not self.enable_auto_transition:
            return False
        
        # Custom condition takes precedence
        if self.use_custom_condition:
            if not self.custom_condition_domain:
                return False
            try:
                safe_dict = {
                    'lead': lead,
                    'len': len,
                    'bool': bool,
                }
                domain = eval(self.custom_condition_domain, {"__builtins__": {}}, safe_dict)
                if not isinstance(domain, list):
                    _logger.error(f"Custom condition domain must be a list, got {type(domain)}")
                    return False
                domain.append(('id', '=', lead.id))
                return bool(self.env['crm.lead'].search_count(domain))
            except Exception as e:
                _logger.error(f"Error evaluating custom condition for lead {lead.id}: {e}")
                return False
        
        # Check basic condition
        if self.require_has_needs:
            if not lead.customer_need_line_ids:
                return False
        
        # If no needs exist and we require any field, return False
        if not lead.customer_need_line_ids:
            # Only pass if we only require has_needs (which is already checked above)
            return self.require_has_needs and not any([
                self.require_spare_name, self.require_epc, self.require_reference,
                self.require_cost, self.require_price, self.require_nature_of_part,
                self.require_vendor, self.require_quantity
            ])
        
        # Check all requirements for each need line
        for line in lead.customer_need_line_ids:
            if self.require_spare_name and not line.spare_name_id:
                return False
            if self.require_epc and not line.epc:
                return False
            if self.require_reference and not line.reference:
                return False
            if self.require_cost and (not line.cost or line.cost <= 0):
                return False
            if self.require_price and (not line.price or line.price <= 0):
                return False
            if self.require_nature_of_part and not line.nature_of_the_part:
                return False
            if self.require_vendor and not line.vendor_company_id:
                return False
            if self.require_quantity and (not line.quantity or line.quantity <= 0):
                return False
        
        # All conditions met
        return True
    
    def write(self, vals):
        """Override write to trigger color code recomputation when colors or thresholds change"""
        start = time.time()
        _logger.info("=== CRON START ===")
        color_fields = ['yellow_color', 'orange_color', 'red_color']
        threshold_fields = ['yellow_threshold', 'orange_threshold', 'red_threshold']
        colors_changed = any(field in vals for field in color_fields)
        thresholds_changed = any(field in vals for field in threshold_fields)
        
        result = super(CrmStageConfig, self).write(vals)

        # If colors or thresholds changed, invalidate computed fields for all leads in this stage
        # This forces Odoo to recompute the fields on next read
        if colors_changed or thresholds_changed:
            for config in self:
                if config.stage_id:
                    leads = self.env['crm.lead'].search([('stage_id', '=', config.stage_id.id)])
                    if leads:
                        # Invalidate the computed fields to force recomputation on next read
                        # Also invalidate card_color_state to force recalculation with new thresholds
                        leads.invalidate_recordset(['card_color_code', 'custom_colors_json', 'card_color_state'])
                        # Force recomputation of card_color_state immediately
                        leads._compute_card_color_state()
                        change_type = 'colors' if colors_changed else 'thresholds'
                        if colors_changed and thresholds_changed:
                            change_type = 'colors and thresholds'
                            
                        _logger.info(f"🔄 Invalidated and recomputed card_color_code, custom_colors_json, and card_color_state for {len(leads)} leads in stage '{config.stage_id.name}' after {change_type} change (Yellow: {config.yellow_color}, Orange: {config.orange_color}, Red: {config.red_color}, Thresholds: Y={config.yellow_threshold}%, O={config.orange_threshold}%, R={config.red_threshold}%)")
        
        elapsed = time.time() - start
        _logger.info(f"=== CRON JOB COMPLETED OLD VERSION: {elapsed:.5f}s ===")
        return result
    
    def toggle_active(self):
        """Toggle active state"""
        for config in self:
            config.active = not config.active
        return True

