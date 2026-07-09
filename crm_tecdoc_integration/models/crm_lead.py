from odoo import models, fields

class CrmLead(models.Model):
    _inherit = 'crm.lead'

    def action_search_tecdoc_parts(self):
        self.ensure_one()
        context = dict(self.env.context)
        context.update({
            'default_crm_id': self.id,
        })
        
        # Set brand if available (using car.brand from car_management)
        if hasattr(self, 'car_brand_id') and self.car_brand_id:
            context['default_search_brand'] = self.car_brand_id.id
        
        # Set model if available (using car.model from car_management)
        if hasattr(self, 'car_model_id') and self.car_model_id:
            context['default_search_model'] = self.car_model_id.id

        return {
            'name': 'TecDoc Smart Search',
            'type': 'ir.actions.act_window',
            'res_model': 'tecdoc.search.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': context,
        }