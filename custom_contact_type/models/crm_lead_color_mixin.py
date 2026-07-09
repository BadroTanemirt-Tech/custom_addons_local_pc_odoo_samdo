from odoo import models, fields, api, _
import logging
import json
from odoo.tools import ormcache


_logger = logging.getLogger(__name__)


class CRMLeadColorMixin(models.AbstractModel):
    """Mixin for CRM Lead color computation logic"""
    _name = 'crm.lead.color.mixin'
    _description = 'CRM Lead Color Mixin'

    # Color-related fields
    card_color_state = fields.Selection([
        ('yellow', 'Yellow'),
        ('orange', 'Orange'),
        ('red', 'Red'),
        ('normal', 'Normal')
    ], string="Card Color State", compute='_compute_card_color_state', store=True, readonly=False)
    
    card_color_code = fields.Char(
        string="Card Color Code",
        compute='_compute_card_color_code',
        store=False,
        help="Hex color code for the card background"
    )
    
    custom_colors_json = fields.Char(
        string="Custom Colors JSON",
        compute='_compute_custom_colors_json',
        store=False,
        help="JSON string containing custom colors (yellow, orange, red) for dynamic color selection"
    )

    @ormcache('self.env.uid')
    def _get_stage_configs_map(self):
        """Get a map of stage configs to avoid duplicated batch loading"""
        if not self:
            return {}
        
        stage_ids = self.mapped('stage_id').ids
        stage_configs = {}
        if stage_ids:
            configs = self.env['crm.stage.config'].search([
                ('stage_id', 'in', stage_ids),
                ('active', '=', True)
            ])
            stage_configs = {config.stage_id.id: config for config in configs}
        return stage_configs

    @api.depends('stage_id', 'stage_entry_date', 'call_1_done', 'call_2_done', 'call_3_done',
                 'call_1_pressed_date', 'call_2_pressed_date', 'call_3_pressed_date', 'is_overdue')
    def _compute_card_color_state(self):
        """
        Compute card color state based on time in stage using configurable thresholds.
        Falls back to default thresholds (50%, 75%, 100%) if no configuration exists.
        Optimized to batch load stage configs.
        """
        if not self:
            return
        
        from datetime import datetime
        now = fields.Datetime.now()
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        
        # Batch load all stage configs in a single query
        stage_configs = self._get_stage_configs_map()
        
        for lead in self:
            try:
                # Exclude Won/Lost stages
                stage_name = lead.stage_id.name if lead.stage_id else ''
                if stage_name in excluded_stage_names:
                    lead.card_color_state = False
                    continue
                
                reference_date, time_limit = lead._get_stage_time_tracking_info()
                if not reference_date or not time_limit:
                    lead.card_color_state = False
                    continue

                time_in_stage = now - reference_date
                total_seconds_limit = time_limit.total_seconds()
                total_seconds_elapsed = time_in_stage.total_seconds()

                if total_seconds_limit > 0:
                    time_percentage = (total_seconds_elapsed / total_seconds_limit) * 100

                    # Get stage configuration from pre-loaded dict
                    stage_config = stage_configs.get(lead.stage_id.id) if lead.stage_id else None
                    
                    if stage_config and stage_config.enable_timer:
                        # Use configurable thresholds via helper method
                        color_state = stage_config.get_color_state(time_percentage)
                        lead.card_color_state = color_state
                    else:
                        # Fallback to default thresholds
                        if time_percentage < 50:
                            lead.card_color_state = 'yellow'
                        elif time_percentage < 75:
                            lead.card_color_state = 'orange'
                        else:
                            lead.card_color_state = 'red'
                else:
                    lead.card_color_state = False

            except Exception as e:
                _logger.error(f"Error computing card color state for lead {lead.id}: {str(e)}")
                lead.card_color_state = False
    
    @api.depends('card_color_state', 'stage_id')
    def _compute_card_color_code(self):
        """
        Compute card color code based on card_color_state and stage configuration.
        Optimized to batch load stage configs.
        """
        if not self:
            return
        
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        default_colors = {
            'yellow': '#FFC107',
            'orange': '#FF9800',
            'red': '#F44336'
        }
        
        # Batch load all stage configs in a single query
        stage_configs = self._get_stage_configs_map()
        
        for lead in self:
            try:
                # Exclude Won/Lost stages
                stage_name = lead.stage_id.name if lead.stage_id else ''
                if stage_name in excluded_stage_names:
                    lead.card_color_code = False
                    continue
                
                if not lead.card_color_state or lead.card_color_state == 'normal':
                    lead.card_color_code = False
                    continue
                
                # Get stage configuration from pre-loaded dict
                stage_config = stage_configs.get(lead.stage_id.id) if lead.stage_id else None
                
                if stage_config and stage_config.enable_timer:
                    # Get custom color code if available
                    color_code = stage_config.get_color_code(lead.card_color_state)
                    lead.card_color_code = color_code
                else:
                    # Fallback to default colors
                    lead.card_color_code = default_colors.get(lead.card_color_state, False)
                    
            except Exception as e:
                _logger.error(f"Error computing card color code for lead {lead.id}: {str(e)}")
                lead.card_color_code = False

    @api.depends('stage_id', 'card_color_state')
    def _compute_custom_colors_json(self):
        """
        Compute custom colors JSON string containing yellow, orange, and red colors
        from stage configuration for dynamic color selection in frontend.
        Optimized to batch load stage configs.
        """
        if not self:
            return
        
        excluded_stage_names = ['Won', 'Lost', 'WON', 'LOST']
        default_json = json.dumps({
            'yellow': '#FFC107',
            'orange': '#FF9800',
            'red': '#F44336',
            'yellow_threshold': 50.0,
            'orange_threshold': 75.0,
            'red_threshold': 100.0
        })
        
        # Batch load all stage configs in a single query
        stage_configs = self._get_stage_configs_map()
        
        for lead in self:
            try:
                # Exclude Won/Lost stages
                stage_name = lead.stage_id.name if lead.stage_id else ''
                if stage_name in excluded_stage_names:
                    lead.custom_colors_json = default_json
                    continue
                
                # Get stage configuration from pre-loaded dict
                stage_config = stage_configs.get(lead.stage_id.id) if lead.stage_id else None
                
                if stage_config and stage_config.enable_timer:
                    # Get custom colors or use defaults
                    yellow_color = stage_config.yellow_color if stage_config.yellow_color and stage_config.yellow_color.strip() else '#FFC107'
                    orange_color = stage_config.orange_color if stage_config.orange_color and stage_config.orange_color.strip() else '#FF9800'
                    red_color = stage_config.red_color if stage_config.red_color and stage_config.red_color.strip() else '#F44336'
                    # Get thresholds
                    yellow_threshold = stage_config.yellow_threshold
                    orange_threshold = stage_config.orange_threshold
                    red_threshold = stage_config.red_threshold
                else:
                    # Default colors
                    yellow_color = '#FFC107'
                    orange_color = '#FF9800'
                    red_color = '#F44336'
                    # Default thresholds
                    yellow_threshold = 50.0
                    orange_threshold = 75.0
                    red_threshold = 100.0
                
                # Create JSON string with colors and thresholds
                colors_dict = {
                    'yellow': yellow_color,
                    'orange': orange_color,
                    'red': red_color,
                    'yellow_threshold': yellow_threshold,
                    'orange_threshold': orange_threshold,
                    'red_threshold': red_threshold
                }
                lead.custom_colors_json = json.dumps(colors_dict)
                
            except Exception as e:
                _logger.error(f"Error computing custom colors JSON for lead {lead.id}: {str(e)}")
                lead.custom_colors_json = default_json

    def update_card_colors_manually(self):
        """Manually trigger card color recomputation"""
        opportunities = self.search([('type', '=', 'opportunity')])
        for opp in opportunities:
            opp._compute_card_color_state()
        _logger.info(f"Manually updated card colors for {len(opportunities)} opportunities")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Card Colors Updated',
                'message': f'Successfully updated colors for {len(opportunities)} opportunities',
                'type': 'success',
                'sticky': False,
            }
        }
