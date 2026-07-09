# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, models
import logging

_logger = logging.getLogger(__name__)


class ResPartner(models.Model):
    _name = "res.partner"
    _inherit = ["mail.thread.phone", "res.partner"]

    def _whatsapp_get_partner(self):
        return self

    def _phone_get_number_fields(self):
        """This method returns the fields to use to find the number to use to
        send an SMS on a record."""
        result = set(super()._phone_get_number_fields())
        result.add("mobile")
        result.add("phone")
        return list(result)
    
    @api.model_create_multi
    def create(self, vals_list):
        """Override create to handle message copying after creation."""
        partners = super().create(vals_list)
        return partners
    
    def message_post(self, *, message_type="notification", **kwargs):
        """Override message_post to copy WhatsApp messages to linked CRM leads."""
        message = super().message_post(message_type=message_type, **kwargs)
        
        # Only process if this is a WhatsApp gateway message sent from chatter
        # Skip if message is being copied from another source (to avoid loops)
        if (kwargs.get("gateway_type") == "whatsapp" or message.gateway_type == "whatsapp") and \
           not self.env.context.get("skip_crm_lead_copy") and \
           not self.env.context.get("no_gateway_notification"):
            # Copy message to all CRM leads linked to this partner
            self._copy_whatsapp_message_to_crm_leads(message, kwargs)
        
        return message
    
    def _copy_whatsapp_message_to_crm_leads(self, message, msg_vals):
        """Copy WhatsApp message sent from partner chatter to all linked CRM leads."""
        if not self or not message:
            return
        
        try:
            # Find all CRM leads linked to this partner
            leads = self.env["crm.lead"].sudo().search([
                ("partner_id", "=", self.id),
            ])
            
            for lead in leads:
                # Check if message already exists on this lead (avoid duplicates)
                existing = self.env["mail.message"].sudo().search([
                    ("model", "=", "crm.lead"),
                    ("res_id", "=", lead.id),
                    ("gateway_message_id", "=", message.id),
                ], limit=1)
                
                if existing:
                    continue
                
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
                
                # Copy message to CRM lead with skip flag to prevent reverse copy
                lead.sudo().with_context(
                    skip_partner_copy=True,  # Prevent copying back to partner
                    no_gateway_notification=True,
                    mail_notify_force_send=False,
                    mail_create_nosubscribe=True,
                    mail_auto_subscribe_no_notify=True,
                ).message_post(**msg_vals)
                _logger.info(
                    "[WhatsApp] Copied message %s from partner %s to CRM lead %s",
                    message.id, self.id, lead.id
                )
        except Exception as e:
            _logger.warning(
                "[WhatsApp] Failed to copy message from partner %s to CRM leads: %s",
                self.id, str(e)
            )
