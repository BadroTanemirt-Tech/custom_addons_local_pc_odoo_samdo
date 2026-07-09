# Copyright 2024
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import api, fields, models, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class WhatsappNavigationWizard(models.TransientModel):
    _name = "whatsapp.navigation.wizard"
    _description = "WhatsApp Navigation Wizard - Choose between Contact and CRM"

    partner_id = fields.Many2one("res.partner", string="Contact", required=True, readonly=True)
    action_type = fields.Selection(
        [
            ("contact", "Contact"),
            ("crm", "CRM"),
        ],
        string="Navigate to",
        required=True,
        default="contact",
    )
    opportunity_id = fields.Many2one(
        "crm.lead",
        string="Opportunity",
        required=False,
        help="Select an opportunity to open (optional - leave empty to see all opportunities)"
    )
    opportunity_ids = fields.Many2many(
        "crm.lead",
        compute="_compute_opportunity_ids",
        string="Available Opportunities"
    )
    no_opportunities = fields.Boolean(
        compute="_compute_opportunity_ids",
        string="No Opportunities Found"
    )
    opportunities_count = fields.Integer(
        compute="_compute_opportunity_ids",
        string="Opportunities Count"
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if self.env.context.get("default_partner_id"):
            res["partner_id"] = self.env.context["default_partner_id"]
        return res

    @api.depends("partner_id", "action_type")
    def _compute_opportunity_ids(self):
        """Compute available opportunities based on partner phone number"""
        for wizard in self:
            if not wizard.partner_id:
                wizard.opportunity_ids = self.env["crm.lead"]
                wizard.no_opportunities = True
                wizard.opportunities_count = 0
                continue
            
            partner = wizard.partner_id
            phone = partner.mobile or partner.phone
            
            if not phone:
                # If no phone, search by partner_id only
                opportunities = self.env["crm.lead"].search(
                    [("partner_id", "=", partner.id)],
                    order="create_date desc",
                )
            else:
                # Search by phone number (mobile or phone field in crm.lead)
                opportunities = self.env["crm.lead"].search(
                    [
                        "|",
                        "|",
                        ("partner_id", "=", partner.id),
                        ("phone", "=", phone),
                        ("mobile", "=", phone),
                    ],
                    order="create_date desc",
                )
            
            wizard.opportunity_ids = opportunities
            wizard.opportunities_count = len(opportunities)
            wizard.no_opportunities = len(opportunities) == 0

    @api.onchange("action_type", "partner_id")
    def _onchange_action_type(self):
        """Search for opportunities by phone number when CRM is selected"""
        if self.action_type == "crm" and self.partner_id:
            # Get partner phone numbers
            partner = self.partner_id
            phone = partner.mobile or partner.phone
            
            if not phone:
                # If no phone, search by partner_id only
                opportunities = self.env["crm.lead"].search(
                    [("partner_id", "=", partner.id)],
                    order="create_date desc",
                )
            else:
                # Search by phone number (mobile or phone field in crm.lead)
                # Also search by partner_id to catch all opportunities
                # Note: We search by partner_id first, then by phone/mobile in crm.lead
                opportunities = self.env["crm.lead"].search(
                    [
                        "|",
                        "|",
                        ("partner_id", "=", partner.id),
                        ("phone", "=", phone),
                        ("mobile", "=", phone),
                    ],
                    order="create_date desc",
                )
            
            # If only one opportunity found, auto-select it
            if len(opportunities) == 1:
                self.opportunity_id = opportunities[0]
            elif len(opportunities) > 1:
                # Multiple opportunities - user must select one
                self.opportunity_id = False
            else:
                # No opportunities found
                self.opportunity_id = False

    def action_navigate(self):
        """Navigate to the selected destination with hard refresh"""
        self.ensure_one()
        partner = self.partner_id
        if not partner.exists():
            raise UserError(_("Contact not found."))

        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', '')

        if self.action_type == "contact":
            # Build URL for Contact form with hard refresh
            url = f"{base_url}/web#id={partner.id}&model=res.partner&view_type=form"
            
        elif self.action_type == "crm":
            # Check if opportunity is selected
            if not self.opportunity_id:
                # Search for opportunities by phone number
                phone = partner.mobile or partner.phone
                
                if not phone:
                    # If no phone, search by partner_id only
                    opportunities = self.env["crm.lead"].search(
                        [("partner_id", "=", partner.id)],
                        order="create_date desc",
                    )
                else:
                    # Search by phone number
                    opportunities = self.env["crm.lead"].search(
                        [
                            "|",
                            "|",
                            ("partner_id", "=", partner.id),
                            ("phone", "=", phone),
                            ("mobile", "=", phone),
                        ],
                        order="create_date desc",
                    )
                
                if not opportunities:
                    # No opportunities found - show list view filtered by partner
                    url = f"{base_url}/web#model=crm.lead&view_type=list&domain=[('partner_id', '=', {partner.id})]"
                elif len(opportunities) == 1:
                    # Only one opportunity - open it directly
                    url = f"{base_url}/web#id={opportunities[0].id}&model=crm.lead&view_type=form"
                else:
                    # Multiple opportunities - show list view filtered by phone
                    if phone:
                        domain = [
                            "|",
                            "|",
                            ("partner_id", "=", partner.id),
                            ("phone", "=", phone),
                            ("mobile", "=", phone),
                        ]
                    else:
                        domain = [("partner_id", "=", partner.id)]
                    domain_str = str(domain).replace("'", '"')
                    url = f"{base_url}/web#model=crm.lead&view_type=list&domain={domain_str}"
            else:
                # Opportunity selected - open it directly
                url = f"{base_url}/web#id={self.opportunity_id.id}&model=crm.lead&view_type=form"
        else:
            return {'type': 'ir.actions.act_window_close'}

        # Send bus notification for hard refresh navigation
        self.env["bus.bus"]._sendone(
            self.env.user.partner_id,
            "mail_gateway_whatsapp/navigate",
            {
                "url": url,
                "hard_refresh": True,
            },
        )
        _logger.info("[WhatsApp Navigation] Hard refresh to: %s", url)
        
        # Close the wizard
        return {'type': 'ir.actions.act_window_close'}

