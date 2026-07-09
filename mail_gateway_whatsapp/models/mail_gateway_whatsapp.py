# Copyright 2024 Dixmit
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import hashlib
import hmac
import logging
import mimetypes
import traceback
from datetime import datetime
from io import StringIO

import requests
import requests_toolbelt

from odoo import _, models
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import html2plaintext

from odoo.addons.base.models.ir_mail_server import MailDeliveryException

_logger = logging.getLogger(__name__)


class MailGatewayWhatsappService(models.AbstractModel):
    _inherit = "mail.gateway.abstract"
    _name = "mail.gateway.whatsapp"
    _description = "Whatsapp Gateway services"

    def _receive_get_update(self, bot_data, req, **kwargs):
        self._verify_update(bot_data, {})
        gateway = self.env["mail.gateway"].browse(bot_data["id"])
        if kwargs.get("hub.verify_token") != gateway.whatsapp_security_key:
            return None
        gateway.sudo().integrated_webhook_state = "integrated"
        response = request.make_response(kwargs.get("hub.challenge"))
        response.status_code = 200
        return response

    def _set_webhook(self, gateway):
        gateway.integrated_webhook_state = "pending"

    def _verify_update(self, bot_data, kwargs):
        signature = request.httprequest.headers.get("x-hub-signature-256")
        if not signature:
            return False
        hex_dig = hmac.new(
            bot_data["webhook_secret"].encode(),
            request.httprequest.data,
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={hex_dig}" == signature

    def _get_channel_vals(self, gateway, token, update):
        result = super()._get_channel_vals(gateway, token, update)
        author = self._get_author(gateway, update)
        for contact in update.get("contacts", []):
            if contact["wa_id"] == token:
                # If author is a partner, use partner.name instead of contact profile name
                if author and author._name == "res.partner":
                    result["name"] = author.name or contact["profile"]["name"]
                else:
                    result["name"] = contact["profile"]["name"]
                continue
        # If no contact found in update but we have an author partner, use partner name
        if author and author._name == "res.partner" and "name" not in result:
            result["name"] = author.name
        return result

    def _receive_update(self, gateway, update):
        if update:
            for entry in update["entry"]:
                for change in entry["changes"]:
                    if change["field"] != "messages":
                        continue
                    for message in change["value"].get("messages", []):
                        chat = self._get_channel(
                            gateway, message["from"], change["value"], force_create=True
                        )
                        if not chat:
                            continue
                        self._process_update(chat, message, change["value"])

    def _process_update(self, chat, message, value):
        chat.ensure_one()
        body = ""
        attachments = []
        if message.get("text"):
            body = message.get("text").get("body")
            
            # Handle slash commands: /contacts, /contact, /crm, /lead
            body_stripped = body.strip().lower()
            if body_stripped in ("/contacts", "/contact"):
                # Get author (partner or guest) from the message
                author = self._get_author(chat.gateway_id, value)
                self._handle_contact_command(chat, author)
                # Don't create a message for the command
                return
            elif body_stripped in ("/crm", "/lead"):
                # Get author (partner or guest) from the message
                author = self._get_author(chat.gateway_id, value)
                self._handle_crm_command(chat, author)
                # Don't create a message for the command
                return
        for key in ["image", "audio", "video", "document", "sticker"]:
            if message.get(key):
                image_id = message.get(key).get("id")
                if image_id:
                    image_info_request = requests.get(
                        f"https://graph.facebook.com/"
                        f"v{chat.gateway_id.whatsapp_version}/{image_id}",
                        headers={
                            "Authorization": f"Bearer {chat.gateway_id.token}",
                        },
                        timeout=10,
                        proxies=self._get_proxies(),
                    )
                    image_info_request.raise_for_status()
                    image_info = image_info_request.json()
                    image_url = image_info["url"]
                else:
                    image_url = message.get(key).get("url")
                if not image_url:
                    continue
                image_request = requests.get(
                    image_url,
                    headers={
                        "Authorization": f"Bearer {chat.gateway_id.token}",
                    },
                    timeout=10,
                    proxies=self._get_proxies(),
                )
                image_request.raise_for_status()
                attachments.append(
                    (
                        "{}{}".format(
                            image_id,
                            mimetypes.guess_extension(image_info["mime_type"]),
                        ),
                        image_request.content,
                    )
                )
        if message.get("location"):
            body += (
                '<a target="_blank" href="https://www.google.com/'
                f'maps/search/?api=1&query={message["location"]["latitude"]},'
                f'{message["location"]["longitude"]}">Location</a>'
            )
        if message.get("contacts"):
            pass
        if len(body) > 0 or attachments:
            # Get author using _get_author method
            # This respects explicit gateway channel links and creates guests for new contacts
            author = self._get_author(chat.gateway_id, value)
            
            # Use sudo() to ensure we have permissions to create messages
            # Prepare message values with proper author information
            chat_context = chat.sudo()
            message_vals = {
                "body": body,
                "gateway_type": "whatsapp",
                "date": datetime.fromtimestamp(int(message["timestamp"])),
                "subtype_xmlid": "mail.mt_comment",
                "message_type": "comment",
                "attachments": attachments,
            }
            
            # IMPORTANT: Set author_id or author_guest_id explicitly
            # If no author is found, we need to prevent message_post from defaulting to current user
            # This ensures incoming messages are NOT marked as self-authored
            author_id_param = False
            author_guest_id_param = False
            
            if author and author._name == "res.partner":
                author_id_param = author.id
            elif author and author._name == "mail.guest":
                author_guest_id_param = author.id
                chat_context = chat_context.with_context(guest=author)
            
            # Create message with sudo() to bypass permission checks
            # Pass author_id/author_guest_id explicitly to prevent _message_compute_author from defaulting to current user
            new_message = chat_context.message_post(
                author_id=author_id_param,
                author_guest_id=author_guest_id_param,
                body=message_vals["body"],
                gateway_type=message_vals["gateway_type"],
                date=message_vals["date"],
                subtype_xmlid=message_vals["subtype_xmlid"],
                message_type=message_vals["message_type"],
                attachments=message_vals["attachments"],
            )
            self._post_process_message(new_message, chat)
            
            # Copy message to res.partner if channel has a partner associated via gateway channel
            if chat.channel_type == "gateway" and chat.gateway_id.gateway_type == "whatsapp":
                # Find partner from res.partner.gateway.channel (more reliable than channel members)
                # This ensures we get the correct partner even if channel members were deleted
                partner = None
                if chat.gateway_id and chat.gateway_channel_token:
                    gateway_channel = self.env["res.partner.gateway.channel"].sudo().search([
                        ("gateway_id", "=", chat.gateway_id.id),
                        ("gateway_token", "=", chat.gateway_channel_token),
                    ], limit=1)
                    if gateway_channel and gateway_channel.partner_id:
                        partner = gateway_channel.partner_id
                
                # Fallback: if no gateway channel found, try channel members
                if not partner:
                    partner_member = chat.channel_member_ids.filtered(
                        lambda m: m.partner_id and m.partner_id != self.env.user.partner_id
                    )[:1]
                    if partner_member and partner_member.partner_id:
                        partner = partner_member.partner_id
                
                if partner:
                    # Check if message already exists on partner (avoid duplicates)
                    existing_message = self.env["mail.message"].sudo().search([
                        ("model", "=", "res.partner"),
                        ("res_id", "=", partner.id),
                        ("gateway_message_id", "=", new_message.id),
                    ], limit=1)
                    if not existing_message:
                        # Create a copy of the message on the partner's chatter with sudo()
                        partner.sudo().message_post(
                            body=body,
                            author_id=author and author._name == "res.partner" and author.id,
                            gateway_type="whatsapp",
                            date=datetime.fromtimestamp(int(message["timestamp"])),
                            subtype_xmlid="mail.mt_comment",
                            message_type="comment",
                            attachments=attachments,
                            gateway_message_id=new_message.id,  # Link to original message in discuss.channel
                        )
                        _logger.info("Copied WhatsApp message %s to partner %s", new_message.id, partner.id)
                    
                    # Also copy to CRM leads linked to this partner
                    self._copy_incoming_message_to_crm_leads(
                        new_message, partner, body, author, message, attachments
                    )
            related_message_id = message.get("context", {}).get("id", False)
            if related_message_id:
                related_message = (
                    self.env["mail.notification"]
                    .search(
                        [
                            ("gateway_channel_id", "=", chat.id),
                            ("gateway_message_id", "=", related_message_id),
                        ]
                    )
                    .mail_message_id
                )
                if related_message and related_message.gateway_message_id:
                    new_related_message = (
                        self.env[related_message.gateway_message_id.model]
                        .browse(related_message.gateway_message_id.res_id)
                        .message_post(
                            body=body,
                            author_id=author
                            and author._name == "res.partner"
                            and author.id,
                            gateway_type="whatsapp",
                            date=datetime.fromtimestamp(int(message["timestamp"])),
                            # message_id=update.message.message_id,
                            subtype_xmlid="mail.mt_comment",
                            message_type="comment",
                            attachments=attachments,
                        )
                    )
                    self._post_process_reply(related_message)
                    new_message.gateway_message_id = new_related_message
                    gateway_thread_data = new_message.sudo().gateway_thread_data
                    new_message._bus_send_store(
                        new_message,
                        {
                            "gateway_thread_data": gateway_thread_data,
                        },
                    )

    def _send(
        self,
        gateway,
        record,
        auto_commit=False,
        raise_exception=False,
        parse_mode=False,
    ):
        message = False
        try:
            attachment_mimetype_map = self._get_whatsapp_mimetype_kind()
            for attachment in record.mail_message_id.attachment_ids:
                if attachment.mimetype not in attachment_mimetype_map:
                    raise UserError(_("Mimetype is not valid"))
                attachment_type = attachment_mimetype_map[attachment.mimetype]
                m = requests_toolbelt.multipart.encoder.MultipartEncoder(
                    fields={
                        "file": (
                            attachment.name,
                            attachment.raw,
                            attachment.mimetype,
                        ),
                        "messaging_product": "whatsapp",
                        # "type": attachment_type
                    },
                )

                response = requests.post(
                    f"https://graph.facebook.com/"
                    f"v{gateway.whatsapp_version}/{gateway.whatsapp_from_phone}/media",
                    headers={
                        "Authorization": f"Bearer {gateway.token}",
                        "content-type": m.content_type,
                    },
                    data=m,
                    timeout=10,
                    proxies=self._get_proxies(),
                )
                response.raise_for_status()
                response = requests.post(
                    f"https://graph.facebook.com/"
                    f"v{gateway.whatsapp_version}/{gateway.whatsapp_from_phone}/messages",
                    headers={"Authorization": f"Bearer {gateway.token}"},
                    json=self._send_payload(
                        record.gateway_channel_id,
                        media_id=response.json()["id"],
                        media_type=attachment_type,
                        media_name=attachment.name,
                    ),
                    timeout=10,
                    proxies=self._get_proxies(),
                )
                response.raise_for_status()
                message = response.json()
            body = self._get_message_body(record)
            if body:
                response = requests.post(
                    f"https://graph.facebook.com/"
                    f"v{gateway.whatsapp_version}/{gateway.whatsapp_from_phone}/messages",
                    headers={"Authorization": f"Bearer {gateway.token}"},
                    json=self._send_payload(record.gateway_channel_id, body=body),
                    timeout=10,
                    proxies=self._get_proxies(),
                )
                response.raise_for_status()
                message = response.json()
        except Exception as exc:
            buff = StringIO()
            traceback.print_exc(file=buff)
            _logger.error(buff.getvalue())
            if raise_exception:
                raise MailDeliveryException(
                    _("Unable to send the whatsapp message")
                ) from exc
            else:
                _logger.warning(f"Issue sending message with id {record.id}: {exc}")
                record.sudo().write(
                    {"notification_status": "exception", "failure_reason": exc}
                )
        if message:
            record.sudo().write(
                {
                    "notification_status": "sent",
                    "failure_reason": False,
                    "gateway_message_id": message["messages"][0]["id"],
                }
            )
        if auto_commit is True:
            # pylint: disable=invalid-commit
            self.env.cr.commit()

    def _send_payload(
        self, channel, body=False, media_id=False, media_type=False, media_name=False
    ):
        whatsapp_template = self.env["mail.whatsapp.template"]
        if self.env.context.get("whatsapp_template_id"):
            whatsapp_template = self.env["mail.whatsapp.template"].browse(
                self.env.context.get("whatsapp_template_id")
            )
        if body:
            payload = {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": channel.gateway_channel_token,
            }
            if whatsapp_template:
                payload.update(
                    {
                        "type": "template",
                        "template": {
                            "name": whatsapp_template.template_name,
                            "language": {"code": whatsapp_template.language},
                        },
                    }
                )
            else:
                payload.update(
                    {
                        "type": "text",
                        "text": {"preview_url": False, "body": html2plaintext(body)},
                    }
                )
            return payload
        if media_id:
            media_data = {"id": media_id}
            if media_type == "document":
                media_data["filename"] = media_name
            return {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": channel.gateway_channel_token,
                "type": media_type,
                media_type: media_data,
            }

    def _get_whatsapp_mimetype_kind(self):
        return {
            "text/plain": "document",
            "application/pdf": "document",
            "application/vnd.ms-powerpoint": "document",
            "application/msword": "document",
            "application/vnd.ms-excel": "document",
            "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document": "document",
            "application/vnd.openxmlformats-officedocument."
            "presentationml.presentation": "document",
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet": "document",
            "audio/aac": "audio",
            "audio/mp4": "audio",
            "audio/mpeg": "audio",
            "audio/amr": "audio",
            "audio/ogg": "audio",
            "image/jpeg": "image",
            "image/png": "image",
            "video/mp4": "video",
            "video/3gp": "video",
            "image/webp": "sticker",
        }

    def _get_author(self, gateway, update):
        """
        Get or create the author for an incoming WhatsApp message.
        
        Priority:
        1. Check for EXPLICIT gateway channel link (created via mail.guest.manage wizard)
           - This respects user's manual linking decisions
        2. Try to find existing partner by phone number (auto-linking)
           - Automatically links WhatsApp contacts with existing Odoo contacts
        3. Try to find existing guest for this gateway/token
        4. Create a new guest (allowing user to use wizard to link later)
        """
        author_id = update.get("messages")[0].get("from")
        if not author_id:
            return False
        
        author_id_str = str(author_id)
        
        # Step 1: Check for EXPLICIT gateway channel link
        # This only exists if user previously merged a guest with a partner via the wizard
        gateway_partner = self.env["res.partner.gateway.channel"].search(
            [
                ("gateway_id", "=", gateway.id),
                ("gateway_token", "=", author_id_str),
            ],
            limit=1
        )
        if gateway_partner and gateway_partner.partner_id:
            _logger.info(
                "[WhatsApp] Found explicit gateway link for token %s → partner %s",
                author_id_str, gateway_partner.partner_id.id
            )
            return gateway_partner.partner_id
        
        # Step 2: Try to find existing partner by phone number (auto-linking)
        # This automatically links incoming WhatsApp contacts with existing Odoo partners
        partner = self._find_partner_by_phone(author_id_str)
        if partner:
            # Create gateway channel link for future messages
            self.env["res.partner.gateway.channel"].create({
                "partner_id": partner.id,
                "gateway_id": gateway.id,
                "gateway_token": author_id_str,
            })
            _logger.info(
                "[WhatsApp] Auto-linked phone %s → partner %s (created gateway channel)",
                author_id_str, partner.id
            )
            return partner
        
        # Step 3: Try to find existing guest for this gateway/token
        guest = self.env["mail.guest"].search(
            [
                ("gateway_id", "=", gateway.id),
                ("gateway_token", "=", author_id_str),
            ],
            limit=1
        )
        if guest:
            _logger.info(
                "[WhatsApp] Found existing guest for token %s → guest %s",
                author_id_str, guest.id
            )
            return guest
        
        # Step 4: Create a new guest
        # User can later use mail.guest.manage wizard to link to existing partner or create new one
        author_vals = self._get_author_vals(gateway, author_id, update)
        if author_vals:
            new_guest = self.env["mail.guest"].create(author_vals)
            _logger.info(
                "[WhatsApp] Created new guest for token %s → guest %s (name: %s)",
                author_id_str, new_guest.id, new_guest.name
            )
            return new_guest

        return False
    
    def _find_partner_by_phone(self, phone_number):
        """
        Find an existing partner by phone number.
        Searches both mobile and phone fields with various formats.
        """
        if not phone_number:
            return False
        
        # Clean the phone number - remove any non-digit characters except +
        phone_clean = ''.join(c for c in phone_number if c.isdigit() or c == '+')
        
        # Try different formats
        phone_variants = [
            phone_clean,                      # Original: +213550276551
            phone_clean.lstrip('+'),          # Without +: 213550276551
            '+' + phone_clean.lstrip('+'),    # Ensure + prefix: +213550276551
        ]
        
        # Also try without country code (last 9-10 digits)
        if len(phone_clean) > 10:
            phone_variants.append(phone_clean[-10:])  # Last 10 digits
            phone_variants.append(phone_clean[-9:])   # Last 9 digits
        
        # Remove duplicates while preserving order
        phone_variants = list(dict.fromkeys(phone_variants))
        
        for phone in phone_variants:
            if not phone:
                continue
            
            # Search in mobile field
            partner = self.env["res.partner"].search([
                "|",
                ("mobile", "ilike", phone),
                ("phone", "ilike", phone),
            ], limit=1)
            
            if partner:
                _logger.info(
                    "[WhatsApp] Found partner %s by phone %s (searched: %s)",
                    partner.id, partner.mobile or partner.phone, phone
                )
                return partner

        return False

    def _get_author_vals(self, gateway, author_id, update):
        for contact in update.get("contacts", []):
            if contact["wa_id"] == author_id:
                return {
                    "name": contact.get("profile", {}).get("name", "Anonymous"),
                    "gateway_id": gateway.id,
                    "gateway_token": str(author_id),
                }

    def _handle_contact_command(self, chat, author):
        """Handle /contact command - show contact or message if not linked"""
        if author and author._name == "res.partner":
            # Partner exists - open navigation wizard
            self._open_navigation_wizard(author.id)
        elif author and author._name == "mail.guest":
            # Guest (no partner linked) - show notification
            self._send_notification(
                _("No Contact Linked"),
                _("This WhatsApp contact is not linked to any Contact in the system yet. "
                  "You can link it by clicking on the sender's name in the WhatsApp conversation."),
                "warning"
            )
        else:
            # Unknown author
            self._send_notification(
                _("Unknown Contact"),
                _("Could not identify the WhatsApp contact."),
                "danger"
            )
    
    def _handle_crm_command(self, chat, author):
        """Handle /crm or /lead command - show opportunities or message if not available"""
        if author and author._name == "res.partner":
            partner = author
            
            # Search for opportunities linked to this partner
            phone = partner.mobile or partner.phone
            if phone:
                opportunities = self.env["crm.lead"].search([
                    "|", "|",
                    ("partner_id", "=", partner.id),
                    ("phone", "=", phone),
                    ("mobile", "=", phone),
                ], order="create_date desc")
            else:
                opportunities = self.env["crm.lead"].search([
                    ("partner_id", "=", partner.id),
                ], order="create_date desc")
            
            if not opportunities:
                # No opportunities - show notification
                self._send_notification(
                    _("No Opportunity Found"),
                    _("There is no CRM opportunity linked to this contact (%s). "
                      "Please create a new opportunity from the CRM module first.") % partner.name,
                    "warning"
                )
            elif len(opportunities) == 1:
                # One opportunity - open it directly
                self._open_crm_opportunity_direct(opportunities[0].id)
            else:
                # Multiple opportunities - open selection wizard
                self._open_crm_selection_wizard(partner.id, opportunities)
        
        elif author and author._name == "mail.guest":
            # Guest (no partner linked) - show notification
            self._send_notification(
                _("No Contact Linked"),
                _("This WhatsApp contact is not linked to any Contact in the system yet, "
                  "so there are no CRM opportunities available. "
                  "First, link this contact to a Contact by clicking on the sender's name, "
                  "then create an opportunity in the CRM module."),
                "warning"
            )
        else:
            # Unknown author
            self._send_notification(
                _("Unknown Contact"),
                _("Could not identify the WhatsApp contact."),
                "danger"
            )
    
    def _send_notification(self, title, message, notification_type="info"):
        """Send a notification to the user via bus"""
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
        _logger.info("[WhatsApp] Sent notification: %s - %s", title, message)
    
    def _open_navigation_wizard(self, partner_id):
        """Open navigation wizard for partner"""
        partner = self.env["res.partner"].browse(partner_id)
        if not partner.exists():
            return
        
        # Send bus notification to open the navigation wizard
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/open_wizard",
            {
                "partner_id": partner_id,
                "action": {
                    "type": "ir.actions.act_window",
                    "res_model": "whatsapp.navigation.wizard",
                    "views": [[False, "form"]],
                    "target": "new",
                    "context": {"default_partner_id": partner_id},
                },
            },
        )
        _logger.info("[WhatsApp] Sent bus notification to open navigation wizard for partner %s", partner_id)

    def _open_partner_form(self, partner_id):
        """Open partner form via JavaScript action"""
        partner = self.env["res.partner"].browse(partner_id)
        if not partner.exists():
            return
        
        # Also send bus notification with action data
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/open_partner",
            {
                "partner_id": partner_id,
                "action": {
                    "type": "ir.actions.act_window",
                    "res_model": "res.partner",
                    "res_id": partner_id,
                    "views": [[False, "form"]],
                    "target": "current",
                },
            },
        )
        _logger.info("[WhatsApp] Sent bus notification to open partner %s", partner_id)
    
    def _open_crm_opportunity_direct(self, opportunity_id):
        """Open a specific CRM opportunity directly"""
        opportunity = self.env["crm.lead"].browse(opportunity_id)
        if not opportunity.exists():
            return
        
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')
        url = f"{base_url}/web#id={opportunity.id}&model=crm.lead&view_type=form"
        
        # Send bus notification with hard refresh for navigation
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/navigate",
            {
                "url": url,
                "hard_refresh": True,
            },
        )
        _logger.info("[WhatsApp] Sent bus notification to open CRM opportunity %s", opportunity_id)
    
    def _open_crm_selection_wizard(self, partner_id, opportunities):
        """Open wizard to select from multiple opportunities"""
        partner = self.env["res.partner"].browse(partner_id)
        if not partner.exists():
            return
        
        # Send bus notification to open the navigation wizard with CRM pre-selected
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/open_wizard",
            {
                "partner_id": partner_id,
                "action": {
                    "type": "ir.actions.act_window",
                    "res_model": "whatsapp.navigation.wizard",
                    "views": [[False, "form"]],
                    "target": "new",
                    "context": {
                        "default_partner_id": partner_id,
                        "default_action_type": "crm",
                    },
                },
                "message": _("%d opportunities found for %s. Please select one.") % (len(opportunities), partner.name),
            },
        )
        _logger.info("[WhatsApp] Sent bus notification to open CRM selection wizard for partner %s", partner_id)
    
    def _open_crm_opportunity(self, partner_id):
        """Open or create CRM opportunity for partner via JavaScript action - DEPRECATED, use _handle_crm_command instead"""
        partner = self.env["res.partner"].browse(partner_id)
        if not partner.exists():
            return
        
        # Find existing opportunities linked to this partner
        opportunities = self.env["crm.lead"].search(
            [("partner_id", "=", partner.id)],
            order="create_date desc",
            limit=1,
        )
        
        if opportunities:
            # Open existing opportunity
            action_data = {
                "type": "ir.actions.act_window",
                "res_model": "crm.lead",
                "res_id": opportunities[0].id,
                "views": [[False, "form"]],
                "target": "current",
            }
        else:
            # Create new opportunity
            opportunity = self.env["crm.lead"].create({
                "name": _("Opportunity for %s") % partner.name,
                "partner_id": partner.id,
            })
            action_data = {
                "type": "ir.actions.act_window",
                "res_model": "crm.lead",
                "res_id": opportunity.id,
                "views": [[False, "form"]],
                "target": "current",
            }
        
        # Send bus notification with action data
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/open_crm",
            {
                "partner_id": partner_id,
                "action": action_data,
            },
        )
        _logger.info("[WhatsApp] Sent bus notification to open CRM for partner %s", partner_id)
    
    def _copy_incoming_message_to_crm_leads(self, new_message, partner, body, author, message_data, attachments):
        """Copy incoming WhatsApp message to all CRM leads linked to this partner."""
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
                    ("gateway_message_id", "=", new_message.id),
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
                    body=body,
                    author_id=author and author._name == "res.partner" and author.id,
                    gateway_type="whatsapp",
                    date=datetime.fromtimestamp(int(message_data["timestamp"])),
                    subtype_xmlid="mail.mt_note",
                    message_type="notification",
                    attachments=attachments,
                    gateway_message_id=new_message.id,
                )
                _logger.info(
                    "[WhatsApp] Copied incoming message %s to CRM lead %s",
                    new_message.id, lead.id
                )
        except Exception as e:
            _logger.warning(
                "[WhatsApp] Failed to copy incoming message to CRM leads: %s", str(e)
            )

    def _get_proxies(self):
        # This hook has been created in order to add a proxy if needed.
        # By default, it does nothing.
        return {}
