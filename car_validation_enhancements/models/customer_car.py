from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import re
import logging
_logger = logging.getLogger(__name__)
class CustomerCar(models.Model):
    _inherit = 'customer.car'

    @api.constrains('vin')
    def _check_vin(self):
        for car in self:
            if car.vin:
                if len(car.vin) != 17:
                    raise ValidationError(_("VIN must be exactly 17 characters long."))
                if any(char in car.vin.upper() for char in ['I', 'O', 'Q']):
                    raise ValidationError(_("VIN contains invalid characters (I, O, or Q)."))

    @api.onchange('vin')
    def _onchange_vin_check_duplicate(self):
        """
        Shows a warning if the VIN already exists for any contact.
        This does not prevent saving.
        """
        if not self.vin:
            return
        domain = [
            ('vin', '=', self.vin.upper()),
        ]
        if isinstance(self.id, int):
            domain.append(('id', '!=', self.id))
        existing_car = self.env['customer.car'].search(domain, limit=1)
        if existing_car:
            owner_name = existing_car.partner_id.name
            car_details = existing_car.display_format or existing_car.name
            message = _(
                "Warning: This VIN '%(vin)s' is already registered for car '%(car_name)s' "
                "owned by '%(owner_name)s'. You can still save if you are sure.",
                vin=self.vin,
                car_name=car_details,
                owner_name=owner_name
            )
            
            return {
                'warning': {
                    'title': _("Duplicate VIN"),
                    'message': message,
                }
            }