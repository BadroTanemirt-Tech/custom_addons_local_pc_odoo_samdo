# Copyright 2024
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class WhatsappChannelDelete(models.TransientModel):
    _name = "whatsapp.channel.delete"
    _description = "Delete WhatsApp Channel and Related Data"

    channel_id = fields.Many2one("discuss.channel", string="Channel", required=True, readonly=True)
    delete_partner = fields.Boolean(
        string="Delete Contact",
        default=False,
        help="If checked, the contact (res.partner) will also be deleted. "
             "If unchecked, only the WhatsApp channel and related gateway data will be deleted."
    )
    partner_id = fields.Many2one("res.partner", string="Contact", readonly=True)
    channel_name = fields.Char(string="Channel Name", readonly=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get("active_model") == "discuss.channel" and self.env.context.get("active_id"):
            channel = self.env["discuss.channel"].browse(self.env.context["active_id"])
            if channel.channel_type != "gateway" or not channel.gateway_id or channel.gateway_id.gateway_type != "whatsapp":
                raise UserError("This action is only available for WhatsApp gateway channels.")
            res["channel_id"] = channel.id
            res["channel_name"] = channel.name
            # Find partner ONLY from res.partner.gateway.channel (most reliable)
            # This ensures we get the correct partner associated with this WhatsApp gateway channel
            # Do NOT use channel members as fallback - they may include other partners not related to this gateway
            if channel.gateway_id and channel.gateway_channel_token:
                gateway_channel = self.env["res.partner.gateway.channel"].search([
                    ("gateway_id", "=", channel.gateway_id.id),
                    ("gateway_token", "=", channel.gateway_channel_token),
                ], limit=1)
                if gateway_channel and gateway_channel.partner_id:
                    res["partner_id"] = gateway_channel.partner_id.id
            # Do not use fallback - if no gateway channel found, there's no associated partner
        return res

    def action_delete(self):
        """Delete the WhatsApp channel and related data"""
        self.ensure_one()
        channel = self.channel_id
        partner = self.partner_id

        if not channel.exists():
            raise UserError("Channel not found.")

        # Save information before deletion
        channel_name = channel.name
        channel_id = channel.id
        partner_id = partner.id if partner else False
        partner_name = partner.name if partner else False
        delete_partner_flag = self.delete_partner

        # Check if partner is linked to an active user BEFORE deleting anything
        # This prevents deleting channel and then failing to delete partner
        if delete_partner_flag and partner_id:
            partner_record = self.env["res.partner"].browse(partner_id)
            if partner_record.exists():
                # Check if partner is linked to an active user using partner.user_ids (computed field)
                # This checks the relationship from partner to user, not from user to partner
                linked_users = partner_record.user_ids.filtered(lambda u: u.active)
                
                if linked_users:
                    # Cannot delete contact linked to active user
                    # Show error before deleting anything
                    user_names = ", ".join([user.display_name for user in linked_users])
                    raise UserError(
                        _("You cannot delete contacts linked to an active user.\n"
                          "You should rather archive them after archiving their associated user.\n\n"
                          "Linked active users: %s\n\n"
                          "Please uncheck 'Delete Contact' if you only want to delete the WhatsApp channel.") % user_names
                    )

        # Get related data before deletion
        gateway_channel = self.env["res.partner.gateway.channel"].search([
            ("gateway_id", "=", channel.gateway_id.id),
            ("gateway_token", "=", channel.gateway_channel_token),
        ])
        
        # Get guests from multiple sources to ensure complete cleanup
        guest_ids = set()
        
        # Source 1: Get guests from channel members
        guest_members = channel.channel_member_ids.filtered(lambda m: m.guest_id)
        for member in guest_members:
            if member.guest_id:
                guest_ids.add(member.guest_id.id)
        
        # Source 2: Get guests by gateway_id and gateway_token (more reliable)
        if channel.gateway_id and channel.gateway_channel_token:
            gateway_guests = self.env["mail.guest"].search([
                ("gateway_id", "=", channel.gateway_id.id),
                ("gateway_token", "=", channel.gateway_channel_token),
            ])
            for guest in gateway_guests:
                guest_ids.add(guest.id)
        
        guest_ids = list(guest_ids)
        _logger.info("Found %d guest(s) to delete: %s", len(guest_ids), guest_ids)

        # Delete gateway channel (res.partner.gateway.channel)
        if gateway_channel:
            gateway_channel.unlink()
            _logger.info("Deleted gateway channel: %s", gateway_channel.id)

        # Delete guests (mail.guest) - Always delete guests from this channel
        # Delete guests BEFORE deleting channel to ensure they are removed
        if guest_ids:
            guests_to_delete = self.env["mail.guest"].browse(guest_ids)
            if guests_to_delete.exists():
                # Use sudo() to ensure we have permission to delete
                guests_to_delete.sudo().unlink()
                _logger.info("Deleted %d guest(s): %s", len(guests_to_delete), guest_ids)

        # Delete WhatsApp messages from partner's chatter
        # These are copies of messages that were displayed in the Contact's WhatsApp tab
        if partner_id:
            # Get all message IDs from the channel being deleted
            channel_message_ids = self.env["mail.message"].sudo().search([
                ("model", "=", "discuss.channel"),
                ("res_id", "=", channel_id),
            ]).ids
            _logger.info("Found %d messages in channel %s", len(channel_message_ids), channel_id)
            
            # Method 1: Delete by gateway_type = whatsapp
            partner_whatsapp_messages = self.env["mail.message"].sudo().search([
                ("model", "=", "res.partner"),
                ("res_id", "=", partner_id),
                ("gateway_type", "=", "whatsapp"),
            ])
            _logger.info("Found %d messages with gateway_type=whatsapp for partner %s", len(partner_whatsapp_messages), partner_id)
            
            # Method 2: Also delete messages that are linked via gateway_message_id to messages in this channel
            # gateway_message_id is a Many2one to mail.message
            if channel_message_ids:
                linked_messages = self.env["mail.message"].sudo().search([
                    ("model", "=", "res.partner"),
                    ("res_id", "=", partner_id),
                    ("gateway_message_id", "in", channel_message_ids),
                ])
                _logger.info("Found %d messages linked via gateway_message_id for partner %s", len(linked_messages), partner_id)
                partner_whatsapp_messages |= linked_messages
            
            if partner_whatsapp_messages:
                msg_count = len(partner_whatsapp_messages)
                partner_whatsapp_messages.unlink()
                _logger.info("Deleted %d WhatsApp message(s) from partner %s chatter", msg_count, partner_id)
            else:
                _logger.info("No WhatsApp messages found to delete from partner %s chatter", partner_id)

        # Delete the channel (discuss.channel)
        # This will cascade delete channel members automatically
        channel.unlink()
        _logger.info("Deleted channel: %s (ID: %s)", channel_name, channel_id)

        # Delete partner if requested (we already checked it's safe above)
        if delete_partner_flag and partner_id:
            partner_record = self.env["res.partner"].browse(partner_id)
            if partner_record.exists():
                # Safe to delete - we already checked it's not linked to active user
                partner_record.unlink()
                _logger.info("Deleted partner: %s (ID: %s)", partner_name, partner_id)
                message = _("Channel '%s' and contact '%s' have been deleted successfully.") % (channel_name, partner_name)
            else:
                message = _("Channel '%s' has been deleted successfully.") % channel_name
        else:
            message = _("Channel '%s' has been deleted successfully.") % channel_name

        # Return action to close wizard and show notification
        # We use act_window_close to close the wizard, and the frontend will handle the reload
        return {
            "type": "ir.actions.act_window_close",
        }

