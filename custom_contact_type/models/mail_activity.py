from odoo import models, api, _
import logging

_logger = logging.getLogger(__name__)


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def action_feedback(self, feedback=False, attachment_ids=None):
        """Override to update reminder status when Reminder 01 activity is done"""
        # Store lead IDs before activity is deleted
        reminder_lead_ids = set()
        for activity in self:
            if activity.res_model == 'crm.lead' and activity.res_id:
                summary = activity.summary or ''
                if 'Reminder 1' in summary or summary.startswith('Reminder 1'):
                    reminder_lead_ids.add(activity.res_id)
        
        result = super().action_feedback(feedback=feedback, attachment_ids=attachment_ids)
        
        # Update reminder status after activity is done
        if reminder_lead_ids:
            self._update_reminder_status(list(reminder_lead_ids), 'done')
        return result

    def unlink(self):
        """Override to update reminder status when Reminder 01 activity is canceled"""
        # Store lead IDs before deletion
        reminder_lead_ids = set()
        for activity in self:
            if activity.res_model == 'crm.lead' and activity.res_id:
                summary = activity.summary or ''
                if 'Reminder 1' in summary or summary.startswith('Reminder 1'):
                    reminder_lead_ids.add(activity.res_id)
        
        result = super().unlink()
        
        # Update reminder status after deletion
        if reminder_lead_ids:
            self._update_reminder_status(list(reminder_lead_ids), 'canceled')
        return result

    def _update_reminder_status(self, lead_ids, action_type):
        """Helper method to update reminder status for leads"""
        if not lead_ids:
            return
        
        try:
            leads = self.env['crm.lead'].browse(lead_ids).exists()
            for lead in leads:
                if lead.vendor_reminder_1_pressed_date and not lead.vendor_reminder_2_pressed_date:
                    lead.vendor_reminder_1_activity_done = True
                    action_text = 'done' if action_type == 'done' else 'canceled'
                    _logger.info(f"Reminder 01 activity {action_text} for lead {lead.name} (ID: {lead.id})")
        except Exception as e:
            _logger.warning(f"Error updating reminder status: {e}")

