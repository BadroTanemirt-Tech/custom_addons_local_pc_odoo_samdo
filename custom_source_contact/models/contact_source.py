from odoo import models, fields, api

class ContactSource(models.Model):
    _inherit = 'contact.source'
    _order = 'is_priority desc, priority_sequence asc, name asc'

    is_priority = fields.Boolean(string="Priority Source", index=True, default=False)
    priority_sequence = fields.Integer(string="Priority Sequence", default=99, index=True)

    @api.model
    def init_priority_sources(self):
        """
        Updates specific sources to be marked as priority so they appear 
        at the top of dropdowns.
        """
        mapping = {
            10: 1,  # GOOGLE ADS
            63: 2,  # Gen AI
            61: 3,  # OUTBOUND VISIT
        }
        for source_id, seq in mapping.items():
            source = self.search([('id', '=', source_id)], limit=1)
            if source:
                source.write({
                    'is_priority': True,
                    'priority_sequence': seq
                })