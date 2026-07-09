from odoo import models, fields, api

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    # Display only: show the currently active version in the settings
    current_app_version = fields.Char(
        string='Current Active Version',
        readonly=True,
        store=False
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if 'current_app_version' in fields_list:
            v_info = self.env['custom.version.history'].sudo().get_current_version_info()
            res['current_app_version'] = v_info.get('version', '0.0.0')
        return res

    def action_open_version_history(self):
        """ Opens the version management list view """
        return {
            'type': 'ir.actions.act_window',
            'name': 'Manage Versions',
            'res_model': 'custom.version.history',
            'view_mode': 'list,form',
            'target': 'current',
        }
