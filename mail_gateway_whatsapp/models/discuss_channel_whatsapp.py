# Copyright 2024 Dixmit
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import api, fields, models


class DiscussChannelWhatsapp(models.Model):
    """Extend discuss.channel to support WhatsApp specific features"""

    _inherit = "discuss.channel"

    is_whatsapp_channel = fields.Boolean(
        compute="_compute_is_whatsapp_channel",
        store=False,
        help="Indicates if this channel is a WhatsApp gateway channel",
    )
    whatsapp_gateway_id = fields.Many2one(
        "mail.gateway",
        compute="_compute_whatsapp_gateway",
        help="WhatsApp gateway if this is a WhatsApp channel",
    )

    @api.depends("gateway_id")
    def _compute_is_whatsapp_channel(self):
        """Check if channel is WhatsApp gateway"""
        for record in self:
            record.is_whatsapp_channel = (
                record.gateway_id
                and record.gateway_id.gateway_type == "whatsapp"
            )

    @api.depends("gateway_id")
    def _compute_whatsapp_gateway(self):
        """Get WhatsApp gateway if exists"""
        for record in self:
            if (
                record.gateway_id
                and record.gateway_id.gateway_type == "whatsapp"
            ):
                record.whatsapp_gateway_id = record.gateway_id
            else:
                record.whatsapp_gateway_id = None

    def get_whatsapp_channels(self):
        """Get all WhatsApp channels for current user"""
        return self.search(
            [
                ("gateway_id.gateway_type", "=", "whatsapp"),
                "|",
                ("member_ids", "in", self.env.user.id),
                ("public", "=", "public"),
            ]
        )
