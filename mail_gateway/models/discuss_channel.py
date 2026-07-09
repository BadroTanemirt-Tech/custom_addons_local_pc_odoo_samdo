# Copyright 2024 Dixmit
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import base64
import logging

from odoo import api, fields, models

from odoo.addons.mail.tools.discuss import Store

_logger = logging.getLogger(__name__)


class MailChannel(models.Model):
    _inherit = "discuss.channel"

    gateway_channel_token = fields.Char(index=True)
    anonymous_name = fields.Char()  # Same field we will use on im_livechat
    gateway_id = fields.Many2one("mail.gateway", index=True)
    
    _sql_constraints = [
        (
            'gateway_channel_unique',
            'UNIQUE(gateway_channel_token, gateway_id)',
            'A channel with this token already exists for this gateway!'
        ),
    ]
    gateway_message_ids = fields.One2many(
        "mail.notification",
        inverse_name="gateway_channel_id",
    )
    company_id = fields.Many2one("res.company", default=False)
    channel_type = fields.Selection(
        selection_add=[("gateway", "Gateway")], ondelete={"gateway": "set default"}
    )
    gateway_token = fields.Char(
        related="gateway_id.token",
        string="Gateway related Token",
        required=False,
    )

    def _to_store(self, store: Store):
        result = super()._to_store(store)
        if not self:
            return result
        for record in self:
            channel_info = {
                "gateway": {
                    "id": record.gateway_id.id,
                    "name": record.gateway_id.name,
                    "type": record.gateway_id.gateway_type,
                },
                "gateway_name": record.gateway_id.name,
                "gateway_id": record.gateway_id.id,
                "gateway_channel_token": record.gateway_channel_token,
            }
            # Add phone number if channel has a partner
            # Get partner from channel members (excluding current user)
            if record.channel_type == "gateway":
                # Find partner member (not current user and not guest)
                partner_member = record.channel_member_ids.filtered(
                    lambda m: m.partner_id and m.partner_id != self.env.user.partner_id
                )[:1]
                if partner_member and partner_member.partner_id:
                    partner = partner_member.partner_id
                    # Get mobile or phone number, ensuring it's not empty or just "+"
                    phone_number = partner.mobile or partner.phone
                    if phone_number and str(phone_number).strip() and str(phone_number).strip() != '+':
                        channel_info["phone_number"] = str(phone_number).strip()
                    # Also add partner_id for reference
                    channel_info["partner_id"] = partner.id
                
                # Add unread message count for current user member
                current_user_member = record.channel_member_ids.filtered(
                    lambda m: m.partner_id == self.env.user.partner_id
                )[:1]
                if current_user_member:
                    channel_info["message_unread_counter"] = current_user_member.message_unread_counter or 0
            store.add(record, channel_info)
        return result

    def _generate_avatar_gateway(self):
        # We will use this function to set a default avatar on each module
        return False

    def _generate_avatar(self):
        if self.channel_type not in ("gateway"):
            return super()._generate_avatar()
        avatar = self._generate_avatar_gateway()
        if not avatar:
            return False
        return base64.b64encode(avatar.encode())

    def execute_whatsapp_command(self, action_type):
        """Execute WhatsApp slash commands from frontend.
        
        This is called from the frontend when user types /contact or /lead.
        It prevents the command from being sent as a message.
        """
        from odoo import _
        
        self.ensure_one()
        
        if self.channel_type != "gateway" or not self.gateway_id:
            return False
        
        partner = self._get_gateway_channel_partner()
        
        _logger.info(
            "[WhatsApp] Command %s: channel=%s, token=%s, partner found=%s",
            action_type, self.id, self.gateway_channel_token, 
            partner.name if partner else "None"
        )
        
        # Handle case when no partner is linked (guest contact)
        if not partner:
            _logger.warning("[WhatsApp] Command %s: No partner found for channel %s", action_type, self.id)
            
            # Try to find the guest for this channel
            guest = self._get_gateway_channel_guest()
            
            if action_type == "contact":
                if guest:
                    # Open guest manager wizard to link/create contact
                    self._open_guest_manager_wizard(guest)
                else:
                    self._send_command_notification(
                        _("No Contact Linked"),
                        _("This WhatsApp contact is not linked to any Contact in the system yet. "
                          "You can link it by clicking on the sender's name in the WhatsApp conversation."),
                        "warning"
                    )
            elif action_type == "crm":
                if guest:
                    # For CRM command, show notification that contact must be linked first
                    # and open guest manager wizard
                    self._send_command_notification(
                        _("No Contact Linked"),
                        _("This WhatsApp contact is not linked to any Contact yet. "
                          "Please link or create a contact first, then create an opportunity in CRM."),
                        "warning"
                    )
                    self._open_guest_manager_wizard(guest)
                else:
                    self._send_command_notification(
                        _("No Contact Linked"),
                        _("This WhatsApp contact is not linked to any Contact in the system yet, "
                          "so there are no CRM opportunities available. "
                          "First, link this contact to a Contact by clicking on the sender's name, "
                          "then create an opportunity in the CRM module."),
                        "warning"
                    )
            return True  # Return True to indicate command was handled (don't send as message)
        
        _logger.info("[WhatsApp] Executing command: %s for partner: %s", action_type, partner.name)
        self._execute_navigate_command(partner, action_type)
        return True

    @api.returns("mail.message", lambda value: value.id)
    def message_post(
        self, *, message_type="notification", gateway_type=False, **kwargs
    ):
        message = super().message_post(
            message_type=message_type,
            gateway_type=gateway_type or self.gateway_id.gateway_type,
            **kwargs,
        )
        if (
            self.gateway_id
            and not self.env.context.get("no_gateway_notification", False)
            and message.message_type != "notification"
        ):
            self.env["mail.notification"].create(
                {
                    "mail_message_id": message.id,
                    "gateway_channel_id": self.id,
                    "notification_type": "gateway",
                    "gateway_type": self.gateway_id.gateway_type,
                }
            ).send_gateway()
            
            # Copy outgoing message to partner's chatter for display in WhatsApp tab
            # This ensures sent messages appear alongside received messages in the contact form
            self._copy_message_to_partner_chatter(message)
            
            # Also copy to CRM leads even if partner copy was skipped
            # This ensures messages sent from partner appear in CRM and vice versa
            # But skip if message already copied from partner/CRM directly (to avoid duplicates)
            if self.env.context.get("skip_partner_chatter_copy") and \
               not self.env.context.get("skip_crm_lead_copy"):
                # If partner copy was skipped, still copy to CRM leads
                partner = self._get_gateway_channel_partner()
                if partner:
                    self._copy_message_to_crm_leads(message, partner)
        
        return message
    
    def _copy_message_to_partner_chatter(self, message):
        """Copy a gateway message to the partner's chatter for unified view.
        
        This ensures that both incoming and outgoing WhatsApp messages
        appear in the partner's chatter when viewing the WhatsApp tab.
        
        Note: We skip copying if the message originated from the partner's chatter
        (to avoid duplicates when user sends from partner form).
        """
        if self.channel_type != "gateway" or not self.gateway_id:
            return
        
        # Skip if this message originated from partner chatter (already exists there)
        # This happens when user sends from partner form's WhatsApp composer
        if self.env.context.get("skip_partner_chatter_copy"):
            return
        
        # Find the partner associated with this gateway channel
        partner = None
        
        # Try to find partner from res.partner.gateway.channel
        if self.gateway_channel_token:
            gateway_channel = self.env["res.partner.gateway.channel"].sudo().search([
                ("gateway_id", "=", self.gateway_id.id),
                ("gateway_token", "=", self.gateway_channel_token),
            ], limit=1)
            if gateway_channel and gateway_channel.partner_id:
                partner = gateway_channel.partner_id
        
        # Fallback: try channel members
        if not partner:
            partner_member = self.channel_member_ids.filtered(
                lambda m: m.partner_id and m.partner_id != self.env.user.partner_id
            )[:1]
            if partner_member and partner_member.partner_id:
                partner = partner_member.partner_id
        
        if not partner:
            return
        
        # Check if a similar message already exists on partner (avoid duplicates)
        # Check by body content and author within the last minute
        from datetime import timedelta
        time_threshold = message.date - timedelta(minutes=1) if message.date else False
        
        duplicate_domain = [
            ("model", "=", "res.partner"),
            ("res_id", "=", partner.id),
            ("body", "=", message.body),
            ("author_id", "=", message.author_id.id if message.author_id else self.env.user.partner_id.id),
        ]
        if time_threshold:
            duplicate_domain.append(("date", ">=", time_threshold))
        
        existing_message = self.env["mail.message"].sudo().search(duplicate_domain, limit=1)
        
        if existing_message:
            _logger.debug(
                "Skipping duplicate gateway message copy to partner %s - message already exists",
                partner.id
            )
            return
        
        # Copy the message to the partner's chatter
        # Use mail_notify_force_send=False and mail_create_nosubscribe=True to prevent email notifications
        try:
            partner.sudo().with_context(
                no_gateway_notification=True,
                mail_notify_force_send=False,
                mail_create_nosubscribe=True,
                mail_auto_subscribe_no_notify=True,
            ).message_post(
                body=message.body,
                author_id=message.author_id.id if message.author_id else self.env.user.partner_id.id,
                gateway_type=self.gateway_id.gateway_type,
                date=message.date,
                subtype_xmlid="mail.mt_note",  # Use note subtype to avoid notifications
                message_type="notification",  # Use notification type to avoid email
                attachment_ids=message.attachment_ids.ids,
                gateway_message_id=message.id,
            )
            _logger.info(
                "Copied outgoing gateway message %s to partner %s chatter",
                message.id, partner.id
            )
            
            # Also copy to CRM leads linked to this partner
            self._copy_message_to_crm_leads(message, partner)
            
        except Exception as e:
            _logger.warning(
                "Failed to copy gateway message %s to partner %s: %s",
                message.id, partner.id, str(e)
            )
    
    def _copy_message_to_crm_leads(self, message, partner):
        """Copy WhatsApp message to all CRM leads linked to this partner."""
        if not partner:
            return
        
        try:
            # Find all CRM leads linked to this partner
            leads = self.env["crm.lead"].sudo().search([
                ("partner_id", "=", partner.id),
            ])
            
            for lead in leads:
                # Check if message already exists on this lead
                existing = self.env["mail.message"].sudo().search([
                    ("model", "=", "crm.lead"),
                    ("res_id", "=", lead.id),
                    ("gateway_message_id", "=", message.id),
                ], limit=1)
                
                if existing:
                    continue
                
                # Copy message to CRM lead
                lead.sudo().with_context(
                    no_gateway_notification=True,
                    mail_notify_force_send=False,
                    mail_create_nosubscribe=True,
                    mail_auto_subscribe_no_notify=True,
                ).message_post(
                    body=message.body,
                    author_id=message.author_id.id if message.author_id else self.env.user.partner_id.id,
                    gateway_type=self.gateway_id.gateway_type,
                    date=message.date,
                    subtype_xmlid="mail.mt_note",
                    message_type="notification",
                    attachment_ids=message.attachment_ids.ids,
                    gateway_message_id=message.id,
                )
                _logger.info(
                    "Copied WhatsApp message %s to CRM lead %s",
                    message.id, lead.id
                )
        except Exception as e:
            _logger.warning(
                "Failed to copy WhatsApp message to CRM leads: %s", str(e)
            )

    def _message_update_content(
        self,
        message,
        body,
        attachment_ids=None,
        partner_ids=None,
        strict=True,
        **kwargs,
    ):
        res = super()._message_update_content(
            message=message,
            body=body,
            attachment_ids=attachment_ids,
            partner_ids=partner_ids,
            strict=strict,
            **kwargs,
        )
        if self.channel_type == "gateway" and message.gateway_notification_ids:
            self.env[
                f"mail.gateway.{self.gateway_id.gateway_type}"
            ]._update_content_after_hook(self, message)
        return res
    def _channel_info(self):
        res = super()._channel_info()
        if self.channel_type == 'gateway':
            res['gateway_type'] = self.gateway_type
        return res
    
    def _get_gateway_channel_partner(self):
        """Get the partner associated with this gateway channel.
        
        IMPORTANT: Only returns a partner if there's an explicit gateway channel link.
        This ensures that internal users added as channel members for notifications
        are not incorrectly returned as the channel's partner.
        """
        if not self.gateway_channel_token or not self.gateway_id:
            return False
        
        # ONLY check for explicit gateway channel link (res.partner.gateway.channel)
        # This is the ONLY reliable way to know if a partner is linked to this WhatsApp contact
        gateway_channel = self.env["res.partner.gateway.channel"].sudo().search([
            ("gateway_id", "=", self.gateway_id.id),
            ("gateway_token", "=", self.gateway_channel_token),
        ], limit=1)
        
        if gateway_channel and gateway_channel.partner_id:
            _logger.info(
                "[WhatsApp] Found gateway channel link: token=%s → partner=%s (id=%s)",
                self.gateway_channel_token, gateway_channel.partner_id.name, gateway_channel.partner_id.id
            )
            return gateway_channel.partner_id
        
        # Do NOT use channel members as fallback - they may include internal users
        # added for notification purposes, not actual WhatsApp contacts
        _logger.info(
            "[WhatsApp] No gateway channel link found for token=%s on gateway=%s",
            self.gateway_channel_token, self.gateway_id.id
        )
        return False
    
    def _get_gateway_channel_guest(self):
        """Get the guest associated with this gateway channel."""
        if not self.gateway_channel_token or not self.gateway_id:
            return False
        
        # Try to find guest from mail.guest
        guest = self.env["mail.guest"].sudo().search([
            ("gateway_id", "=", self.gateway_id.id),
            ("gateway_token", "=", self.gateway_channel_token),
        ], limit=1)
        
        if guest:
            return guest
        
        # Fallback: try to find guest from channel members
        guest_member = self.channel_member_ids.filtered(
            lambda m: m.guest_id
        )[:1]
        if guest_member and guest_member.guest_id:
            return guest_member.guest_id
        
        return False
    
    def _open_guest_manager_wizard(self, guest):
        """Open the guest manager wizard to link/create a contact."""
        if not guest:
            return
        
        # Send bus notification to open the guest manager wizard
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/open_wizard",
            {
                "action": {
                    "type": "ir.actions.act_window",
                    "res_model": "mail.guest.manage",
                    "views": [[False, "form"]],
                    "target": "new",
                    "context": {"default_guest_id": guest.id},
                },
            },
        )
        _logger.info("[WhatsApp] Opening guest manager wizard for guest %s", guest.id)
    
    def _send_command_notification(self, title, message, notification_type="info"):
        """Send a notification to the user via bus for WhatsApp commands."""
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/notification",
            {
                "title": title,
                "message": message,
                "type": notification_type,
                "sticky": True,
            },
        )
        _logger.info("[WhatsApp] Command notification: %s - %s", title, message)
    
    def _execute_navigate_command(self, partner, action_type):
        """Execute navigation commands (/contact, /crm) - sends URL for hard refresh."""
        from odoo import _
        
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        
        if action_type == "contact":
            # Go directly to the Contact form (no wizard needed - there's only one contact)
            url = f"{base_url}/web#id={partner.id}&model=res.partner&view_type=form"
            self.env["bus.bus"]._sendone(
                self.env.user.partner_id,
                "mail_gateway_whatsapp/navigate",
                {
                    "url": url,
                    "hard_refresh": True,
                },
            )
            _logger.info("[WhatsApp] Opening contact form for partner %s (URL: %s)", partner.id, url)
            
        elif action_type == "crm":
            # Search for opportunities linked to this partner
            Lead = self.env["crm.lead"]
            phone = partner.mobile or partner.phone
            
            if phone:
                opportunities = Lead.search([
                    "|", "|",
                    ("partner_id", "=", partner.id),
                    ("phone", "=", phone),
                    ("mobile", "=", phone),
                ], order="create_date desc")
            else:
                opportunities = Lead.search([
                    ("partner_id", "=", partner.id),
                ], order="create_date desc")
            
            if not opportunities:
                # No opportunities - show notification
                self._send_command_notification(
                    _("No Opportunity Found"),
                    _("There is no CRM opportunity linked to this contact (%s). "
                      "Please create a new opportunity from the CRM module first.") % partner.name,
                    "warning"
                )
            elif len(opportunities) == 1:
                # One opportunity - open it directly
                url = f"{base_url}/web#id={opportunities[0].id}&model=crm.lead&view_type=form"
                self.env["bus.bus"]._sendone(
                    self.env.user.partner_id,
                    "mail_gateway_whatsapp/navigate",
                    {
                        "url": url,
                        "hard_refresh": True,
                    },
                )
                _logger.info("[WhatsApp] Opening CRM opportunity %s for partner %s", opportunities[0].id, partner.id)
            else:
                # Multiple opportunities - open selection wizard
                self.env["bus.bus"]._sendone(
                    self.env.user.partner_id,
                    "mail_gateway_whatsapp/open_wizard",
                    {
                        "partner_id": partner.id,
                        "action": {
                            "type": "ir.actions.act_window",
                            "res_model": "whatsapp.navigation.wizard",
                            "views": [[False, "form"]],
                            "target": "new",
                            "context": {
                                "default_partner_id": partner.id,
                                "default_action_type": "crm",
                            },
                        },
                        "message": _("%d opportunities found for %s. Please select one.") % (len(opportunities), partner.name),
                    },
                )
                _logger.info("[WhatsApp] Opening CRM selection wizard for partner %s (%d opportunities)", 
                            partner.id, len(opportunities))
