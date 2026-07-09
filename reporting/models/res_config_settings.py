# -*- coding: utf-8 -*-
from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    invoice_terms_id = fields.Many2one(
        'reporting.terms',
        string='Default Invoice Terms',
        domain="[('type', '=', 'invoice')]",
        config_parameter='reporting.invoice_terms_id'
    )
    proposal_terms_id = fields.Many2one(
        'reporting.terms',
        string='Default Proposal Terms',
        domain="[('type', '=', 'proposal')]",
        config_parameter='reporting.proposal_terms_id'
    )
