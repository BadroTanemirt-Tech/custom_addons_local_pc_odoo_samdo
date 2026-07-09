# Copyright 2022 CreuBlanca
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, models
from odoo.exceptions import UserError


class MailThread(models.AbstractModel):
    _inherit = "mail.thread"

    def _get_whatsapp_channel_vals(self, token, gateway, partner):
        result = {
            "gateway_channel_token": token,
            "gateway_id": gateway.id,
        }
        if partner:
            result["partner_id"] = partner.id
            # Use partner.name instead of display_name to avoid email in name
            result["name"] = partner.name or partner.display_name
        return result

    def _whatsapp_get_channel(self, field_name, gateway, force_create=True):
        """
        Get or create WhatsApp channel for the record.
        
        :param field_name: Field name containing the phone number
        :param gateway: WhatsApp gateway
        :param force_create: If True, create channel if it doesn't exist. 
                            If False, return None if channel doesn't exist.
        :return: discuss.channel or None
        """
        sanitized_number = self._phone_format(number=self[field_name])
        if not sanitized_number:
            raise UserError(_("Phone cannot be sanitized"))
        # Avoid the plus sign prefix to match the whatsapp token
        sanitized_number = sanitized_number.replace("+", "")
        partner = self._whatsapp_get_partner()
        
        # Check if gateway channel exists for this partner and gateway
        # Note: constraint is UNIQUE(partner_id, gateway_id), not including gateway_token
        gateway_channel = self.env["res.partner.gateway.channel"].search(
            [
                ("partner_id", "=", partner.id),
                ("gateway_id", "=", gateway.id),
            ],
            limit=1
        )
        
        if not gateway_channel:
            if not force_create:
                # Don't create channel, just return None
                return None
            # Create new gateway channel only if it doesn't exist and force_create is True
            try:
                gateway_channel = self.env["res.partner.gateway.channel"].create(
                    {
                        "name": gateway.name,
                        "partner_id": partner.id,
                        "gateway_id": gateway.id,
                        "gateway_token": sanitized_number,
                    }
                )
            except Exception:
                # If creation fails (e.g., due to race condition), try to fetch it again
                gateway_channel = self.env["res.partner.gateway.channel"].search(
                    [
                        ("partner_id", "=", partner.id),
                        ("gateway_id", "=", gateway.id),
                    ],
                    limit=1
                )
                # If still not found and force_create is False, return None
                if not gateway_channel and not force_create:
                    return None
        
        return self.env["mail.gateway.whatsapp"]._get_channel(
            gateway,
            sanitized_number,
            {
                "contacts": [
                    {
                        "wa_id": sanitized_number,
                        "profile": {"name": partner.name or partner.display_name},
                    }
                ],
                "messages": [{"from": sanitized_number}],
            },
            force_create=force_create,
        )

    def _whatsapp_get_partner(self):
        if "partner_id" in self._fields:
            return self.partner_id
        return None
