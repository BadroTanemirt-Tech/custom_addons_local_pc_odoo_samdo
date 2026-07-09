# Copyright 2024 Dixmit
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo import http
from odoo.http import request


class WhatsappDiscussController(http.Controller):
    """Controller for WhatsApp Discuss app"""

    @http.route("/discuss/whatsapp", auth="user", type="http")
    def whatsapp_discuss(self, **kwargs):
        """Render WhatsApp-only discuss interface"""
        user = request.env.user
        whatsapp_channels = request.env["discuss.channel"].get_whatsapp_channels()
        
        return request.render(
            "mail_gateway_whatsapp.whatsapp_discuss_app_template",
            {
                "user": user,
                "channels": whatsapp_channels,
            },
        )

    @http.route("/discuss/whatsapp/channels", auth="user", type="json")
    def get_whatsapp_channels(self):
        """Get WhatsApp channels as JSON for frontend"""
        whatsapp_channels = request.env["discuss.channel"].get_whatsapp_channels()
        return {
            "channels": [
                {
                    "id": channel.id,
                    "name": channel.name,
                    "displayName": channel.display_name,
                    "avatarUrl": channel.avatar_128,
                    "gateway_id": channel.gateway_id.id,
                    "gateway_type": channel.gateway_id.gateway_type,
                }
                for channel in whatsapp_channels
            ]
        }

    @http.route("/discuss-whatsapp/channel/<int:channel_id>", auth="user", type="http")
    def whatsapp_channel(self, channel_id, **kwargs):
        """Handle WhatsApp channel URLs for hard refresh support"""
        # Verify channel exists and is a WhatsApp channel
        channel = request.env["discuss.channel"].browse(channel_id)
        if not channel.exists() or channel.channel_type != "gateway" or not channel.gateway_id or channel.gateway_id.gateway_type != "whatsapp":
            return request.not_found()
        
        # Redirect to the main WhatsApp discuss app with the channel as active
        return request.redirect(f"/web#action=mail_gateway_whatsapp.whatsapp_discuss_client_action&active_id=discuss.channel_{channel_id}")