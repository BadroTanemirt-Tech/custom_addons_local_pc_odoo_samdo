# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import logging
from odoo import models, fields, api, _

_logger = logging.getLogger(__name__)


class MailGuestManage(models.TransientModel):
    _name = "mail.guest.manage"
    _description = "Assign gateway guest to a partner"

    guest_id = fields.Many2one("mail.guest", required=True)
    partner_id = fields.Many2one("res.partner")

    def create_partner(self):
        """Create a new partner and refresh WhatsApp page if needed."""
        self.ensure_one()

        # Prepare partner values
        vals = self._get_partner_vals()

        # Create partner using your custom model logic
        partner = self.env["res.partner"].create(vals)

        # Merge guest data as before
        self._merge_partner(partner)

        # Get the channel ID from partner after merge (after merge, guest members are replaced with partner members)
        channel_id = None
        if self.guest_id.gateway_id:
            # Find channel from partner (after merge, guest member is replaced with partner member)
            member = self.env["discuss.channel.member"].search([
                ("partner_id", "=", partner.id),
                ("channel_id.channel_type", "=", "gateway"),
                ("channel_id.gateway_id", "=", self.guest_id.gateway_id.id),
            ], limit=1)
            if member:
                channel_id = member.channel_id.id
            else:
                # Fallback: try to find channel from guest gateway_token
                # Search for channel by gateway_channel_token
                channel = self.env["discuss.channel"].search([
                    ("channel_type", "=", "gateway"),
                    ("gateway_id", "=", self.guest_id.gateway_id.id),
                    ("gateway_channel_token", "=", self.guest_id.gateway_token),
                ], limit=1)
                if channel:
                    channel_id = channel.id

        # Return action to close wizard and open partner form with hard refresh
        # After reload, redirect to the created partner form
        if channel_id:
            # Return action that opens partner form and triggers hard reload
            # This will close the wizard, reload the page, then open the partner form
            return {
                "type": "ir.actions.act_window",
                "res_model": "res.partner",
                "res_id": partner.id,
                "view_mode": "form",
                "target": "current",
                "context": {
                    **self.env.context,
                    "hard_reload_after_open": True,
                },
            }
        
        # Fallback: Return the form view action with context to refresh WhatsApp after save
        return {
            "type": "ir.actions.act_window",
            "res_model": "res.partner",
            "res_id": partner.id,
            "view_mode": "form",
            "target": "current",
            "context": {
                **self.env.context,
                "refresh_whatsapp_after_save": True,
                "whatsapp_channel_id": self.guest_id.gateway_id and self.guest_id.gateway_id.id or False,
            },
        }



    def _get_partner_vals(self):
        """Generate partner creation values compatible with custom_contact_type logic."""
        mobile_number = f"+{self.guest_id.gateway_token}" if self.guest_id.gateway_token else '+'
        vals = {
            "name": self.guest_id.name or _("New Contact"),
            "partner_custom_type": "person",
            "mobile": mobile_number,
            "contact_source": 12,
        }
        
        # Try to detect country from mobile number
        if mobile_number and mobile_number != '+':
            import re
            mobile_digits = re.sub(r'\D', '', mobile_number)
            if mobile_digits:
                # Try to match country code from phone number
                for length in range(4, 0, -1):
                    if len(mobile_digits) >= length:
                        potential_code = mobile_digits[:length]
                        try:
                            country = self.env['res.country'].search(
                                [('phone_code', '=', int(potential_code))], limit=1
                            )
                            if country:
                                vals['mobile_country_id'] = country.id
                                break
                        except ValueError:
                            continue
        
        # If no country detected, use company country as default
        if not vals.get('mobile_country_id') and self.env.user.company_id.country_id:
            vals['mobile_country_id'] = self.env.user.company_id.country_id.id
        
        return vals

    def _merge_partner(self, partner):
        self.ensure_one()
        _logger.info("[Guest Merge] Starting merge for guest_id=%s → partner_id=%s", self.guest_id.id, partner.id)

        # Link gateway channel if applicable
        if self.guest_id.gateway_id:
            self.env["res.partner.gateway.channel"].create({
                "name": self.guest_id.gateway_id.name,
                "partner_id": partner.id,
                "gateway_id": self.guest_id.gateway_id.id,
                "gateway_token": self.guest_id.gateway_token,
            })
            _logger.info(
                "[Guest Merge] Created gateway link for partner=%s on gateway=%s (%s)",
                partner.id, self.guest_id.gateway_id.name, self.guest_id.gateway_token,
            )

        # Move channel members from guest to partner
        members = self.env["discuss.channel.member"].search([("guest_id", "=", self.guest_id.id)])
        for member in members:
            vals = self._channel_member_vals(member, partner)
            self.env["discuss.channel.member"].create(vals)
            _logger.info("[Guest Merge] Moved member id=%s to partner=%s", member.id, partner.id)
            member.unlink()

        # Reassign all guest-authored messages
        messages = self.env["mail.message"].search([("author_guest_id", "=", self.guest_id.id)])
        _logger.info("[Guest Merge] Found %s messages for guest_id=%s", len(messages), self.guest_id.id)

        for msg in messages:
            _logger.debug(
                "[Guest Merge] Updating message id=%s | old author_guest_id=%s → author_id=%s",
                msg.id, msg.author_guest_id.id if msg.author_guest_id else None, partner.id,
            )
            msg.write({
                "author_id": partner.id,
                "author_guest_id": False,  # ensure clean switch
            })

        # Cleanup guest if needed (optional)
        # self.guest_id.active = False
        _logger.info("[Guest Merge] Merge completed successfully for partner_id=%s", partner.id)

    def _channel_member_vals(self, member, partner):
        return {
            "guest_id": False,
            "channel_id": member.channel_id.id,
            "partner_id": partner.id,
        }

    def merge_partner(self):
        self._merge_partner(self.partner_id)
        return self.partner_id.get_formview_action()
