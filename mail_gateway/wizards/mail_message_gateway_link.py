# Copyright 2024 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)

class MailMessageGatewayLink(models.TransientModel):
    _name = "mail.message.gateway.link"
    _description = "Link message from gateway"

    message_id = fields.Many2one("mail.message")
    resource_ref = fields.Reference(
        string="To",
        selection="_selection_target_model",
        required=True,
    )

    @api.model
    def _selection_target_model(self):
        allowed_models = ['calendar.event', 'res.partner', 'discuss.channel', 'crm.lead']
        models = self.env['ir.model'].search([('model', 'in', allowed_models)])        
        return [(model.model, model.name) for model in models]



    def link_message(self):

        if not self.resource_ref:
            raise UserError("Please select a record to link this message to before proceeding.")

        # Create a copy of the message instead of moving the original (Copy instead of Cut)
        # Get all fields from the original message
        message_vals = {
            "model": self.resource_ref._name,
            "res_id": self.resource_ref.id,
            "message_type": self.message_id.message_type,
            "subtype_id": self.message_id.subtype_id.id if self.message_id.subtype_id else False,
            "subject": self.message_id.subject,
            "body": self.message_id.body,
            "author_id": self.message_id.author_id.id if self.message_id.author_id else False,
            "author_guest_id": self.message_id.author_guest_id.id if self.message_id.author_guest_id else False,
            "email_from": self.message_id.email_from,
            "reply_to": self.message_id.reply_to,
            "date": self.message_id.date,
            "gateway_type": self.message_id.gateway_type,
            "gateway_message_id": self.message_id.id,  # Link to original message (for reference)
        }
        
        # Copy attachments if any (use (4, id) to link existing attachments, not duplicate them)
        if self.message_id.attachment_ids:
            message_vals["attachment_ids"] = [(4, att_id) for att_id in self.message_id.attachment_ids.ids]
        
        # Create the new message
        new_message = self.env["mail.message"].create(message_vals)
        
        # If this record has a gateway channel, attach it
        gateway_channel = self.env["res.partner.gateway.channel"].search([
            ("partner_id", "=", self.resource_ref.id)
        ], limit=1)

        if gateway_channel:
            new_message.write({
                "gateway_message_ids": [(4, gateway_channel.id)],
            })
            _logger.info("Linked message %s to gateway channel %s", new_message.id, gateway_channel.id)

        _logger.info("Message %s copied from %s and linked to %s(%s)", 
                     new_message.id, self.message_id.id, self.resource_ref._name, self.resource_ref.id)
