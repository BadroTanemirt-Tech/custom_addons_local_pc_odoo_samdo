from odoo import models, fields, api, _
from datetime import timedelta
import logging

_logger = logging.getLogger(__name__)


class CRMLeadTimerMixin(models.AbstractModel):
    """Mixin for CRM Lead timer and overdue logic"""
    _name = 'crm.lead.timer.mixin'
    _description = 'CRM Lead Timer Mixin'

    # Timer-related fields
    stage_entry_date = fields.Datetime(string='Stage Entry Date', readonly=True, help="Date when the opportunity entered the current stage")
    is_overdue = fields.Boolean(string="Is Overdue", compute='_compute_is_overdue', store=True, copy=False)
    stage_timer_deadline = fields.Datetime(
        string="Stage Timer Deadline",
        compute='_compute_stage_timer_info',
        store=False,
        help="Represents when the current stage timer expires based on automation rules."
    )
    stage_timer_seconds_total = fields.Integer(
        string="Stage Timer Total Seconds",
        compute='_compute_stage_timer_info',
        store=False,
        help="Total amount of seconds allocated to the current stage timer."
    )
    stage_timer_seconds_left = fields.Integer(
        string="Stage Timer Seconds Left",
        compute='_compute_stage_timer_info',
        store=False,
        help="Remaining seconds before the current stage timer elapses."
    )
    stage_timer_state = fields.Selection(
        [
            ('disabled', 'Not Tracked'),
            ('ok', 'On Track'),
            ('warning', 'Warning'),
            ('danger', 'Critical'),
            ('expired', 'Expired'),
        ],
        string="Stage Timer State",
        compute='_compute_stage_timer_info',
        store=False,
        help="Visual state for the kanban timer based on the remaining time."
    )
    stage_timer_display = fields.Char(
        string="Stage Timer Display",
        compute='_compute_stage_timer_info',
        store=False,
        help="Readable countdown text rendered on the kanban card."
    )

    def _get_stage_time_tracking_info(self):
        """
        Returns a tuple (reference_date, time_limit) that represents when the timer
        started and how long it lasts for the current stage, using configurable settings.
        Falls back to hardcoded values if no configuration exists.
        """
        self.ensure_one()
        
        stage_name = self.stage_id.name if self.stage_id else ''
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        if stage_name in excluded_stage_names:
            return False, False

        # Try to get configuration for this stage
        stage_config = self.env['crm.stage.config'].get_config_for_stage(self.stage_id.id)
        
        # Initialize stage_entry_date for old stages that don't have it
        reference_date = self.stage_entry_date
        if not reference_date:
            # For old stages without stage_entry_date, use create_date as fallback
            reference_date = self.create_date or fields.Datetime.now()
            # Auto-initialize stage_entry_date for old stages (only if stage_config exists and timer is enabled)
            if stage_config and stage_config.enable_timer:
                # Only auto-initialize if we're in a stage that has timer enabled
                # This prevents unnecessary writes for stages that don't need timers
                self.stage_entry_date = reference_date
                _logger.info(f"🔄 Auto-initialized stage_entry_date for old lead {self.name} (Stage: {stage_name})")
        
        time_limit = None

        if stage_config and stage_config.enable_timer:
            # Use configurable settings
            time_limit = stage_config.get_time_limit(self)
            if stage_config.is_waiting_response and self.stage_id.name == 'Waiting for Response':
                # Adjust reference date for Waiting for Response stage
                if not self.call_1_done:
                    reference_date = self.stage_entry_date
                elif self.call_1_done and not self.call_2_done:
                    reference_date = self.call_1_pressed_date or reference_date
                elif self.call_1_done and self.call_2_done and not self.call_3_done:
                    reference_date = self.call_2_pressed_date or reference_date
                elif self.call_1_done and self.call_2_done and self.call_3_done:
                    reference_date = self.call_3_pressed_date or reference_date
        else:
            # Fallback to hardcoded values
            if stage_name == 'New Lead':
                time_limit = timedelta(days=1)
            elif stage_name == 'Needs Identification':
                time_limit = timedelta(days=2)
            elif stage_name == 'Vendor Sourcing':
                time_limit = timedelta(days=1)
            elif stage_name == 'Proposal Sent':
                time_limit = timedelta(days=1)
            elif stage_name == 'Waiting for Response':
                if not self.call_1_done:
                    time_limit = timedelta(days=1)
                elif self.call_1_done and not self.call_2_done:
                    reference_date = self.call_1_pressed_date or reference_date
                    time_limit = timedelta(days=1)
                elif self.call_1_done and self.call_2_done and not self.call_3_done:
                    reference_date = self.call_2_pressed_date or reference_date
                    time_limit = timedelta(days=2)
                elif self.call_1_done and self.call_2_done and self.call_3_done:
                    reference_date = self.call_3_pressed_date or reference_date
                    time_limit = timedelta(days=3)

        if not reference_date or not time_limit:
            return False, False

        return reference_date, time_limit

    @api.depends('stage_id', 'stage_entry_date', 'call_1_done', 'call_2_done', 'call_3_done',
                 'call_1_pressed_date', 'call_2_pressed_date', 'call_3_pressed_date')
    def _compute_is_overdue(self):
        """
        Compute is_overdue flag based on time in stage.
        True when time percentage >= 100% (red_threshold).
        Optimized to batch load stage configs.
        """
        if not self:
            return
        
        now = fields.Datetime.now()
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        
        # Batch load all stage configs in a single query
        stage_ids = self.mapped('stage_id').ids
        stage_configs = {}
        if stage_ids:
            configs = self.env['crm.stage.config'].search([
                ('stage_id', 'in', stage_ids),
                ('active', '=', True)
            ])
            stage_configs = {config.stage_id.id: config for config in configs}
        
        for lead in self:
            try:
                # Exclude Won/Lost stages
                stage_name = lead.stage_id.name if lead.stage_id else ''
                if stage_name in excluded_stage_names:
                    lead.is_overdue = False
                    continue
                
                reference_date, time_limit = lead._get_stage_time_tracking_info()
                if not reference_date or not time_limit:
                    lead.is_overdue = False
                    continue

                time_in_stage = now - reference_date
                total_seconds_limit = time_limit.total_seconds()
                total_seconds_elapsed = time_in_stage.total_seconds()

                if total_seconds_limit > 0:
                    time_percentage = (total_seconds_elapsed / total_seconds_limit) * 100
                    
                    # Get stage configuration from pre-loaded dict
                    stage_config = stage_configs.get(lead.stage_id.id) if lead.stage_id else None
                    
                    if stage_config and stage_config.enable_timer:
                        # Overdue when percentage >= red_threshold (default 100%)
                        lead.is_overdue = time_percentage >= stage_config.red_threshold
                    else:
                        # Default: overdue when >= 100%
                        lead.is_overdue = time_percentage >= 100.0
                else:
                    lead.is_overdue = False

            except Exception as e:
                _logger.error(f"Error computing is_overdue for lead {lead.id}: {str(e)}")
                lead.is_overdue = False

    def _format_stage_timer_display(self, seconds_left):
        """Format seconds into readable countdown"""
        seconds_left = max(int(seconds_left), 0)
        if seconds_left <= 0:
            return _('Expired')
        days, remainder = divmod(seconds_left, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes, seconds = divmod(remainder, 60)
        if days:
            return _('%s d %02d:%02d:%02d') % (days, hours, minutes, seconds)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    @api.depends('stage_id', 'stage_entry_date', 'call_1_done', 'call_2_done', 'call_3_done',
                 'call_1_pressed_date', 'call_2_pressed_date', 'call_3_pressed_date')
    def _compute_stage_timer_info(self):
        """Compute the data necessary to render the live stage timer on the kanban card."""
        now = fields.Datetime.now()
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        for lead in self:
            # Exclude Won/Lost stages
            stage_name = lead.stage_id.name if lead.stage_id else ''
            if stage_name in excluded_stage_names:
                lead.stage_timer_deadline = False
                lead.stage_timer_seconds_total = 0
                lead.stage_timer_seconds_left = 0
                lead.stage_timer_state = 'disabled'
                lead.stage_timer_display = False
                continue
            
            reference_date, time_limit = lead._get_stage_time_tracking_info()
            if not reference_date or not time_limit:
                lead.stage_timer_deadline = False
                lead.stage_timer_seconds_total = 0
                lead.stage_timer_seconds_left = 0
                lead.stage_timer_state = 'disabled'
                lead.stage_timer_display = False
                continue

            deadline = reference_date + time_limit
            total_seconds = int(time_limit.total_seconds())
            seconds_left = int((deadline - now).total_seconds())

            lead.stage_timer_deadline = deadline
            lead.stage_timer_seconds_total = max(total_seconds, 0)
            lead.stage_timer_seconds_left = seconds_left

            if lead.is_overdue:
                lead.stage_timer_state = 'expired'
                lead.stage_timer_display = _('Expired')
                continue

            safe_seconds_left = max(seconds_left, 0)
            ratio_left = safe_seconds_left / total_seconds if total_seconds else 0

            if ratio_left <= 0.25:
                lead.stage_timer_state = 'danger'
            elif ratio_left <= 0.5:
                lead.stage_timer_state = 'warning'
            else:
                lead.stage_timer_state = 'ok'

            lead.stage_timer_display = lead._format_stage_timer_display(safe_seconds_left)

    def action_restart_stage_timer(self):
        """Restart the stage timer by resetting stage_entry_date to current time."""
        self.ensure_one()
        self.write({
            'stage_entry_date': fields.Datetime.now(),
            'is_overdue': False,
            'call_1_done': False,
            'call_2_done': False,
            'call_3_done': False,
            'call_1_pressed_date': False,
            'call_2_pressed_date': False,
            'call_3_pressed_date': False,
        })
        _logger.info(f"Stage timer restarted for opportunity {self.name}")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Timer Restarted'),
                'message': _('Stage timer has been restarted for %s') % self.name,
                'type': 'success',
                'sticky': False,
            }
        }
    
    def action_stop_stage_timer(self):
        """Stop the stage timer by clearing stage_entry_date."""
        self.ensure_one()
        self.write({
            'stage_entry_date': False,
            'is_overdue': False,
        })
        _logger.info(f"Stage timer stopped for opportunity {self.name}")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Timer Stopped'),
                'message': _('Stage timer has been stopped for %s') % self.name,
                'type': 'info',
                'sticky': False,
            }
        }
