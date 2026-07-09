from odoo import models, fields, api

class DateRangeWizard(models.TransientModel):
    _name = 'date.range.wizard'
    _description = 'Date Range Filter Wizard'

    date_from = fields.Date(string='From Date', required=True)
    date_to = fields.Date(string='To Date', required=True)
    
    target_model = fields.Char(string='Model Name')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res['target_model'] = self.env.context.get('default_target_model', 'crm.lead')
        return res

    def action_apply_filter(self):
        self.ensure_one()

        domain = [
            ('create_date', '>=', self.date_from),
            ('create_date', '<=', self.date_to)
        ]
        
        return {
            'type': 'ir.actions.act_window',
            'name': 'Filter results',
            'res_model': self.target_model,
            'view_mode': 'list,form',
            'domain': domain,
            'target': 'current',
        }