from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        res = super().button_validate()
        for picking in self:
            if picking.picking_type_code == 'outgoing':
                sale_order = picking.sale_id
                if sale_order and sale_order.opportunity_id:
                    sale_order.opportunity_id._mark_opportunity_as_won()
        return res
