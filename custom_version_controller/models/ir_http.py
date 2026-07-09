from odoo import models
from odoo.http import request

class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    def session_info(self):
        result = super(IrHttp, self).session_info()
        user = request.env.user
        
        # Get currently released version
        v_history = request.env['custom.version.history'].sudo()
        released_version = v_history.search([('is_released', '=', True)], limit=1)
        
        if released_version:
            result['custom_version'] = released_version.version_number
            result['custom_changelog'] = released_version.changelog
            
            # Check if we should show the popup (if user hasn't seen THIS specific version)
            show_popup = user.last_seen_version_id.id != released_version.id
            result['show_version_popup'] = show_popup
            result['version_informations'] = released_version.version_informations
            result['is_breaking'] = released_version.is_breaking
        else:
            result['custom_version'] = '0.0.0'
            result['show_version_popup'] = False
            
        return result
