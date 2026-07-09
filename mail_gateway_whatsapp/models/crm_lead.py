# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models
import logging

_logger = logging.getLogger(__name__)


class CrmLead(models.Model):
    _name = "crm.lead"
    _inherit = ["crm.lead"]

    def message_post(self, *, message_type="notification", **kwargs):
        """Override message_post to copy WhatsApp messages to linked partner."""
        message = super().message_post(message_type=message_type, **kwargs)
        
        # Only process if this is a WhatsApp gateway message sent from chatter
        # Skip if message is being copied from another source (to avoid loops)
        if (kwargs.get("gateway_type") == "whatsapp" or message.gateway_type == "whatsapp") and \
           not self.env.context.get("skip_partner_copy") and \
           not self.env.context.get("no_gateway_notification"):
            # Copy message to linked partner if exists
            if self.partner_id:
                self._copy_whatsapp_message_to_partner(message, kwargs)
        
        return message
    
    def _copy_whatsapp_message_to_partner(self, message, msg_vals):
        """Copy WhatsApp message sent from CRM lead chatter to linked partner."""
        if not self or not message or not self.partner_id:
            return
        
        try:
            partner = self.partner_id
            
            # Check if message already exists on partner (avoid duplicates)
            existing = self.env["mail.message"].sudo().search([
                ("model", "=", "res.partner"),
                ("res_id", "=", partner.id),
                ("gateway_message_id", "=", message.id),
            ], limit=1)
            
            if existing:
                return
            
            # Build message values with author info (partner or guest)
            msg_vals = {
                "body": message.body,
                "gateway_type": "whatsapp",
                "date": message.date,
                "subtype_xmlid": "mail.mt_note",
                "message_type": "notification",
                "attachment_ids": message.attachment_ids.ids,
                "gateway_message_id": message.id,
            }
            # Preserve author info (either partner or guest)
            if message.author_id:
                msg_vals["author_id"] = message.author_id.id
            if message.author_guest_id:
                msg_vals["author_guest_id"] = message.author_guest_id.id
            if not message.author_id and not message.author_guest_id:
                msg_vals["author_id"] = self.env.user.partner_id.id
            
            # Copy message to partner with skip flag to prevent reverse copy
            partner.sudo().with_context(
                skip_crm_lead_copy=True,  # Prevent copying back to CRM leads
                no_gateway_notification=True,
                mail_notify_force_send=False,
                mail_create_nosubscribe=True,
                mail_auto_subscribe_no_notify=True,
            ).message_post(**msg_vals)
            _logger.info(
                "[WhatsApp] Copied message %s from CRM lead %s to partner %s",
                message.id, self.id, partner.id
            )
        except Exception as e:
            _logger.warning(
                "[WhatsApp] Failed to copy message from CRM lead %s to partner: %s",
                self.id, str(e)
            )

