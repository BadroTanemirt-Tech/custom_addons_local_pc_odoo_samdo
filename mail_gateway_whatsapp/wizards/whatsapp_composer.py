# Copyright 2022 CreuBlanca
# Copyright 2024 Tecnativa - Carlos López
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import datetime

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class WhatsappComposer(models.TransientModel):
    _name = "whatsapp.composer"
    _description = "Compose a whatsapp message"

    res_model = fields.Char("Document Model Name")
    res_id = fields.Integer("Document ID")
    number_field_name = fields.Char()
    find_gateway = fields.Boolean()
    gateway_id = fields.Many2one(
        "mail.gateway", domain=[("gateway_type", "=", "whatsapp")], required=True
    )
    template_id = fields.Many2one(
        "mail.whatsapp.template",
        domain="""[
            ('gateway_id', '=', gateway_id),
            ('state', '=', 'approved'),
            ('is_supported', '=', True)
        ]""",
    )
    body = fields.Text("Message")
    is_required_template = fields.Boolean(compute="_compute_is_required_template")

    @api.depends("res_model", "res_id", "number_field_name", "gateway_id")
    def _compute_is_required_template(self):
        MailMessage = self.env["mail.message"]
        for wizard in self:
            if (
                not wizard.res_model
                or not wizard.gateway_id
                or not wizard.number_field_name
            ):
                wizard.is_required_template = False
                continue
            record = self.env[wizard.res_model].browse(wizard.res_id)
            is_required_template = True
            # Use force_create=False to avoid creating channel when just checking template requirement
            channel = record._whatsapp_get_channel(
                wizard.number_field_name, wizard.gateway_id, force_create=False
            )
            if channel:
                last_message = MailMessage.search(
                    [
                        ("gateway_type", "=", "whatsapp"),
                        ("model", "=", channel._name),
                        ("res_id", "=", channel.id),
                    ],
                    order="date desc",
                    limit=1,
                )
                if last_message:
                    delta = (datetime.now() - last_message.date).total_seconds() / 3600
                    if delta < 24.0:
                        is_required_template = False
            wizard.is_required_template = is_required_template

    @api.onchange("gateway_id")
    def onchange_gateway_id(self):
        self.template_id = False

    @api.onchange("template_id")
    def onchange_template_id(self):
        if self.template_id:
            self.body = self.template_id.body

    @api.model
    def default_get(self, fields):
        result = super().default_get(fields)
        gateways = self.env["mail.gateway"].search([("gateway_type", "=", "whatsapp")])
        result["find_gateway"] = len(gateways) != 1
        if not result["find_gateway"]:
            result["gateway_id"] = gateways.id
        return result

    def _action_send_whatsapp(self):
        record = self.env[self.res_model].browse(self.res_id)
        if not record:
            return
        channel = record._whatsapp_get_channel(self.number_field_name, self.gateway_id)
        channel.with_context(whatsapp_template_id=self.template_id.id).message_post(
            body=self.body, subtype_xmlid="mail.mt_comment", message_type="comment"
        )

    def action_view_whatsapp(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id)
        if not record:
            return False
        
        # Get phone number and sanitize it
        phone_number = record[self.number_field_name]
        if not phone_number:
            raise UserError(_("Phone number is required to open WhatsApp chat."))
        
        sanitized_number = record._phone_format(number=phone_number)
        if not sanitized_number:
            raise UserError(_("Phone number cannot be sanitized. Please check the phone number format."))
        
        # Remove plus sign to match WhatsApp token format
        sanitized_number = sanitized_number.replace("+", "")
        
        # Check if WhatsApp channel exists for this phone number
        channel_id = self.gateway_id._get_channel_id(sanitized_number)
        
        if not channel_id:
            # Channel doesn't exist - show warning
            partner_name = record.display_name if hasattr(record, 'display_name') else record.name
            raise UserError(
                _("This contact '%(partner_name)s' does not have a WhatsApp channel. "
                  "A WhatsApp channel will be created when you send the first message to this contact.",
                  partner_name=partner_name)
            )
        
        # Channel exists - open it
        channel = self.env["discuss.channel"].browse(channel_id)
        if channel and channel.gateway_id.gateway_type == "whatsapp":
            active_id = f"{channel._name}_{channel.id}"
            return {
                "type": "ir.actions.client",
                "tag": "mail_gateway_whatsapp.discuss",
                "context": {"active_id": active_id},
                "params": {"active_id": active_id},
            }
        
        return False

    def action_send_whatsapp(self):
        self.ensure_one()
        if not self.body:
            raise UserError(_("Body is required"))
        self._action_send_whatsapp()
        return False
