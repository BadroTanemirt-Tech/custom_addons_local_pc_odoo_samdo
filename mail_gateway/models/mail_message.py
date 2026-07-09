# Copyright 2024 Dixmit
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).


from odoo import api, fields, models

from odoo.addons.mail.tools.discuss import Store


class MailMessage(models.Model):
    _inherit = "mail.message"

    gateway_type = fields.Selection(
        selection=lambda r: r.env["mail.gateway"]._fields["gateway_type"].selection
    )
    
    gateway_notification_ids = fields.One2many(
        "mail.notification",
        inverse_name="mail_message_id",
        domain=[("notification_type", "=", "gateway")],
    )
    gateway_channel_ids = fields.Many2many(
        "res.partner.gateway.channel", compute="_compute_gateway_channel_ids"
    )
    gateway_channel_data = fields.Json(compute="_compute_gateway_channel_ids")
    gateway_message_ids = fields.One2many(
        "mail.message",
        inverse_name="gateway_message_id",
        string="Child gateway messages",
    )
    gateway_message_id = fields.Many2one(
        "mail.message", string="Original gateway message"
    )
    gateway_thread_data = fields.Json(compute="_compute_gateway_thread_data")

    @api.depends("gateway_message_id")
    def _compute_gateway_thread_data(self):
        for record in self:
            gateway_thread_data = {}
            if record.gateway_message_id:
                gateway_thread_data.update(
                    {
                        "name": record.gateway_message_id.record_name,
                        "id": record.gateway_message_id.res_id,
                        "model": record.gateway_message_id.model,
                    }
                )
            record.gateway_thread_data = gateway_thread_data

    @api.depends("notification_ids", "gateway_message_ids")
    def _compute_gateway_channel_ids(self):
        for record in self:
            if self.env.user.has_group("mail_gateway.gateway_user"):
                partners = record.notification_ids.res_partner_id
                channels = partners.gateway_channel_ids.filtered(
                    lambda r, messages=record.gateway_message_ids: (
                        r.gateway_token,
                        r.gateway_id.id,
                    )
                    not in [
                        (
                            notification.gateway_channel_id.gateway_channel_token,
                            notification.gateway_channel_id.gateway_id.id,
                        )
                        for notification in messages.gateway_notification_ids
                    ]
                )
            else:
                channels = self.env["res.partner.gateway.channel"]
            record.gateway_channel_ids = channels
            record.gateway_channel_data = {
                "channels": channels.ids,
                "partners": channels.partner_id.ids,
            }

    @api.depends("gateway_notification_ids")
    def _compute_gateway_channel_id(self):
        for rec in self:
            if rec.gateway_notification_ids:
                rec.gateway_channel_id = rec.gateway_notification_ids[
                    0
                ].gateway_channel_id

    def _to_store(
        self,
        store: Store,
        /,
        *,
        fields=None,
        format_reply=True,
        msg_vals=None,
        for_current_user=False,
        add_followers=False,
        followers=None,
    ):
        result = super()._to_store(
            store,
            fields=fields,
            format_reply=format_reply,
            msg_vals=msg_vals,
            for_current_user=for_current_user,
            add_followers=add_followers,
            followers=followers,
        )
        for record in self:
            store.add(
                record,
                {
                    "gateway_type": record.gateway_type,
                    "gateway_channel_data": record.gateway_channel_data,
                    "gateway_thread_data": record.gateway_thread_data,
                },
            )
        return result

    def _send_to_gateway_thread(self, gateway_channel_id):
        chat_id = gateway_channel_id.gateway_id._get_channel_id(
            gateway_channel_id.gateway_token
        )
        channel = self.env["discuss.channel"].browse(chat_id)
        # Add skip_partner_chatter_copy context to avoid duplicate message on partner
        # when sending from partner's chatter (message already exists there)
        # Also add skip_crm_lead_copy if message is from partner or CRM to avoid duplicate copies
        context = {"skip_partner_chatter_copy": True}
        if self.model in ("res.partner", "crm.lead"):
            context["skip_crm_lead_copy"] = True
        channel.with_context(**context).message_post(
            **self._get_gateway_thread_message_vals()
        )
        if not self.gateway_type:
            self.gateway_type = gateway_channel_id.gateway_id.gateway_type
        self.env["mail.notification"].create(
            {
                "notification_status": "sent",
                "mail_message_id": self.id,
                "gateway_channel_id": channel.id,
                "notification_type": "gateway",
                "gateway_type": gateway_channel_id.gateway_id.gateway_type,
            }
        )
        return {}

    def _get_gateway_thread_message_vals(self):
        return {
            "body": self.body,
            "attachment_ids": self.attachment_ids.ids,
            "subtype_id": self.subtype_id.id,
            "author_id": self.env.user.partner_id.id,
            "gateway_message_id": self.id,
            "message_type": "comment",
        }

    def _author_to_store(self, store: Store):
        """Override to include type in author reference for proper Persona lookup.
        
        The frontend's Persona model uses a composite ID of (type, id).
        Without the type, the frontend cannot find the correct Persona record.
        """
        from odoo.tools.misc import limited_field_access_token
        import logging
        _logger = logging.getLogger(__name__)
        
        for message in self:
            data = {
                "author": False,
                "email_from": message.email_from,
            }
            # sudo: mail.message: access to author is allowed
            if guest_author := message.sudo().author_guest_id:
                _logger.info("[Gateway] Message %s has guest author: %s (id=%s)", 
                           message.id, guest_author.name, guest_author.id)
                # Add guest data to store with all required fields for avatar display
                # The frontend maps "mail.guest" to "Persona" and adds type: "guest"
                guest_data = {
                    "id": guest_author.id,
                    "name": guest_author.name or "Unknown",
                    "write_date": guest_author.write_date,
                    "avatar_128_access_token": limited_field_access_token(guest_author, "avatar_128"),
                }
                store.add("mail.guest", guest_data)
                # Include type in the reference so frontend can find the Persona
                data["author"] = {"id": guest_author.id, "type": "guest"}
            # sudo: mail.message: access to author is allowed
            elif author := message.sudo().author_id:
                _logger.info("[Gateway] Message %s has partner author: %s (id=%s)", 
                           message.id, author.name, author.id)
                # Add partner data to store with all required fields
                # The frontend maps "res.partner" to "Persona" and adds type: "partner"
                partner_data = {
                    "id": author.id,
                    "name": author.name or "Unknown",
                    "write_date": author.write_date,
                    "is_company": author.is_company,
                    "avatar_128_access_token": limited_field_access_token(author, "avatar_128"),
                }
                # Check if partner has a user
                if author.user_ids:
                    partner_data["user"] = {"id": author.user_ids[0].id}
                store.add("res.partner", partner_data)
                # Include type in the reference so frontend can find the Persona
                data["author"] = {"id": author.id, "type": "partner"}
            else:
                _logger.info("[Gateway] Message %s has no author", message.id)
            store.add(message, data)
