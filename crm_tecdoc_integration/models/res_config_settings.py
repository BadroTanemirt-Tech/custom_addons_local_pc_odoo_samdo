from odoo import models, fields

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    tecdoc_api_key = fields.Char(string="TecDoc API Key", config_parameter='tecdoc.api_key')
    tecdoc_provider_id = fields.Integer(string="Provider ID", config_parameter='tecdoc.provider_id')
    tecdoc_api_url = fields.Char(
        string="API Endpoint", 
        default="https://webservice.tecalliance.services/pegasus-3-0/services/TecdocToCatDLB.jsonEndpoint",
        config_parameter='tecdoc.api_url'
    )