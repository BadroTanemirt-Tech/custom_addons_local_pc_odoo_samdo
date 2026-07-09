from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)

class ProductCompatibility(models.Model):
    _inherit = 'product.compatibility'

    @api.model_create_multi
    def create(self, vals_list):
        compatibilities = super().create(vals_list)
        for comp in compatibilities.filtered(lambda c: c.brand_id and c.model_id and c.engine_id):
            domain = [
                ('brand_id', '=', comp.brand_id.id),
                ('model_id', '=', comp.model_id.id),
                ('engine_id', '=', comp.engine_id.id),
            ]
            customer_cars = self.env['customer.car'].search(domain)
            partners_to_notify = customer_cars.mapped('partner_id')
            
            if partners_to_notify:
                product_name = comp.product_template_id.name
                car_name = f"{comp.brand_id.name} {comp.model_id.name}"
                body = _("<p>Dear Customer, a new part, <strong>%s</strong>, is now available and is compatible with your car: <strong>%s</strong>.</p>") % (product_name, car_name)
                
                for partner in partners_to_notify:
                    try:
                        partner.message_post(body=body, subject=_("New Spare Part for your %s") % car_name, message_type='comment', subtype_xmlid='mail.mt_comment')
                    except Exception as e:
                        _logger.error(f"Failed to send notification to partner {partner.id}: {e}")
        return compatibilities