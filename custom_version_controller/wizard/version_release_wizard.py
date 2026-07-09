from odoo import models, fields, api, _

class CustomVersionReleaseWizard(models.TransientModel):
    _name = 'custom.version.release.wizard'
    _description = 'Confirm Version Release'

    version_id = fields.Many2one('custom.version.history', string='Version', required=True)
    from_version = fields.Char(string='Current Version', readonly=True)
    to_version = fields.Char(string='Target Version', readonly=True)
    is_breaking = fields.Boolean(string='Is Breaking Change', readonly=True)
    version_informations = fields.Html(string='Detailed Informations', readonly=True)
    message = fields.Text(string='Confirmation Message', compute='_compute_message')

    @api.depends('from_version', 'to_version', 'is_breaking')
    def _compute_message(self):
        for record in self:
            warning = _("\n\n⚠️ WARNING: This version contains breaking changes!") if record.is_breaking else ""
            record.message = _("You are about to switch the active version from %s to %s.%s\n\n"
                               "The detailed informations will be shown to all users once.") % (
                record.from_version, record.to_version, warning
            )

    def action_confirm_release(self):
        """ The actual logic to release the version. """
        self.ensure_one()
        v_history = self.env['custom.version.history']
        
        # 1. Unrelease all currently released versions
        v_history.sudo().search([('is_released', '=', True)]).write({'is_released': False})
        
        # 2. Release the new one
        self.version_id.sudo().write({
            'is_released': True,
            'release_date': fields.Datetime.now(),
            'released_by': self.env.user.id
        })
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Version %s has been released.') % self.to_version,
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.client', 'tag': 'reload_context'},
            }
        }
