# -*- coding: utf-8 -*-
from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to log activity creation for CRM leads"""
        activities = super().create(vals_list)
        
        # Log activity creation for CRM leads
        for activity in activities:
            if activity.res_model == 'crm.lead' and activity.res_id:
                try:
                    lead = self.env['crm.lead'].browse(activity.res_id)
                    if lead.exists():
                        description = f"Created activity: {activity.activity_type_id.name if activity.activity_type_id else 'Activity'}"
                        if activity.summary:
                            description += f" - {activity.summary}"
                        
                        self.env['crm.audit.log'].create_log(
                            res_model='crm.lead',
                            res_id=activity.res_id,
                            action_type='write',
                            description=description,
                            record_name=lead.name or f"Opportunity #{lead.id}",
                            opportunity_name=lead.name or False,
                            stage_name=lead.stage_id.name if lead.stage_id else False,
                            new_values={'activity_created': {
                                'activity_type': activity.activity_type_id.name if activity.activity_type_id else '',
                                'summary': activity.summary or '',
                                'date_deadline': str(activity.date_deadline) if activity.date_deadline else None
                            }}
                        )
                except Exception as e:
                    _logger.error(f"Error creating audit log for activity creation (activity #{activity.id if activity else 'unknown'}): {e}", exc_info=True)
        
        return activities

    def action_feedback(self, feedback=False, attachment_ids=None):
        """Override to log activity completion for CRM leads"""
        # Store activity info before it's deleted
        activities_info = []
        for activity in self:
            if activity.res_model == 'crm.lead' and activity.res_id:
                activities_info.append({
                    'id': activity.id,
                    'res_id': activity.res_id,
                    'res_model': activity.res_model,
                    'summary': activity.summary or '',
                    'activity_type_id': activity.activity_type_id.name if activity.activity_type_id else '',
                    'user_id': activity.user_id.id if activity.user_id else False,
                })
        
        # Call parent method (will call custom_contact_type if installed, then base mail.activity)
        result = super().action_feedback(feedback=feedback, attachment_ids=attachment_ids)
        
        # Log activity completion for CRM leads
        for activity_info in activities_info:
            try:
                # Get the lead to get its name
                lead = self.env['crm.lead'].browse(activity_info['res_id'])
                if lead.exists():
                    description = f"Done activity: {activity_info['activity_type_id']}"
                    if activity_info['summary']:
                        description += f" - {activity_info['summary']}"
                    if feedback:
                        description += f" (Feedback: {feedback[:100]})"
                    
                    self.env['crm.audit.log'].create_log(
                        res_model='crm.lead',
                        res_id=activity_info['res_id'],
                        action_type='write',
                        description=description,
                        record_name=lead.name or f"Opportunity #{lead.id}",
                        opportunity_name=lead.name or False,
                        stage_name=lead.stage_id.name if lead.stage_id else False,
                        new_values={'activity_done': {
                            'activity_type': activity_info['activity_type_id'],
                            'summary': activity_info['summary'],
                            'feedback': feedback[:200] if feedback else None
                        }}
                    )
            except Exception as e:
                _logger.error(f"Error creating audit log for activity done (activity #{activity_info.get('id', 'unknown')}): {e}", exc_info=True)
        
        return result

    def unlink(self):
        """Override to log activity cancellation/deletion for CRM leads"""
        # Store activity info before deletion
        activities_info = []
        for activity in self:
            if activity.res_model == 'crm.lead' and activity.res_id:
                # Only log if it's not being deleted as part of action_feedback (which we already log)
                # We can check if state is 'done' - if so, it was already logged in action_feedback
                if activity.state != 'done':
                    activities_info.append({
                        'id': activity.id,
                        'res_id': activity.res_id,
                        'res_model': activity.res_model,
                        'summary': activity.summary or '',
                        'activity_type_id': activity.activity_type_id.name if activity.activity_type_id else '',
                    })
        
        # Call parent method (will call custom_contact_type if installed, then base mail.activity)
        result = super().unlink()
        
        # Log activity cancellation for CRM leads (only if not done via action_feedback)
        for activity_info in activities_info:
            try:
                # Get the lead to get its name
                lead = self.env['crm.lead'].browse(activity_info['res_id'])
                if lead.exists():
                    description = f"Cancelled activity: {activity_info['activity_type_id']}"
                    if activity_info['summary']:
                        description += f" - {activity_info['summary']}"
                    
                    self.env['crm.audit.log'].create_log(
                        res_model='crm.lead',
                        res_id=activity_info['res_id'],
                        action_type='delete',  # Cancelled is considered as Delete
                        description=description,
                        record_name=lead.name or f"Opportunity #{lead.id}",
                        opportunity_name=lead.name or False,
                        stage_name=lead.stage_id.name if lead.stage_id else False
                    )
            except Exception as e:
                _logger.error(f"Error creating audit log for activity cancellation (activity #{activity_info.get('id', 'unknown')}): {e}", exc_info=True)
        
        return result

