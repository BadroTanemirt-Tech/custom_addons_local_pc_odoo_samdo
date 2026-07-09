from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class CustomVersionHistory(models.Model):
    _name = 'custom.version.history'
    _description = 'Version History'
    _order = 'release_date desc, create_date desc'

    version_number = fields.Char(string='Version Number', required=True, default="1.0.0")
    changelog = fields.Text(string='Changelog', required=True)
    version_informations = fields.Html(string='Version Informations', help="Detailed info shown to users once after release.")
    is_breaking = fields.Boolean(string='Is Breaking Change', default=False)
    release_date = fields.Datetime(string='Release Date', readonly=True)
    released_by = fields.Many2one('res.users', string='Released By', readonly=True)
    is_released = fields.Boolean(string='Is Released', default=False, copy=False)

    @api.constrains('is_released')
    def _check_single_release(self):
        """ Constraint to ensure only one version can be released at a time. """
        for record in self:
            if record.is_released:
                others = self.search([('is_released', '=', True), ('id', '!=', record.id)])
                if others:
                    raise ValidationError(_("Only one version can be released at a time."))

    def action_release_confirm(self):
        """ Opens the confirmation wizard before releasing. """
        self.ensure_one()
        current_v = self.sudo().search([('is_released', '=', True)], limit=1)
        
        return {
            'name': _('Confirm Version Release'),
            'type': 'ir.actions.act_window',
            'res_model': 'custom.version.release.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_from_version': current_v.version_number if current_v else 'None',
                'default_to_version': self.version_number,
                'default_is_breaking': self.is_breaking,
                'default_version_informations': self.version_informations,
                'default_version_id': self.id,
            }
        }

    @api.model
    def get_current_version_info(self):
        """ Returns the currently released version info. """
        released_version = self.sudo().search([('is_released', '=', True)], limit=1)
        if released_version:
            return {
                'version': released_version.version_number,
                'changelog': released_version.changelog
            }
        return {
            'version': '0.0.0',
            'changelog': 'No version information available.'
        }

    @api.model
    def mark_version_as_seen(self):
        """ Update the current user's last_seen_version_id to the currently released version. """
        released_version = self.sudo().search([('is_released', '=', True)], limit=1)
        if released_version:
            self.env.user.sudo().write({'last_seen_version_id': released_version.id})
        return True
