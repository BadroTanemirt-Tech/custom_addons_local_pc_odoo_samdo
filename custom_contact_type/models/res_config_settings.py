from odoo import fields, models

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'
    group_crm_stage_manager = fields.Boolean(
        "Manage CRM Stages",
        group='sales_team.group_sale_manager',
        implied_group='custom_contact_type.group_crm_stage_manager'
    )