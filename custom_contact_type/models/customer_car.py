from odoo import models, fields, api
from odoo.tools import _

def _get_year_selection(self):
    year_list = []
    for y in range(2025, 1999, -1): 
        year_list.append((str(y), str(y)))
    return year_list

class CustomerCar(models.Model):
    _inherit = [ 'prefix.only.m2m.mixin', 'mail.thread', 'mail.activity.mixin' ]
    _name = 'customer.car'
    _description = 'Customer Car'
    _order = 'partner_id, sequence, name'
    _rec_name = 'name'

    sequence = fields.Integer(string='N',default=1, readonly=True, copy=False)
    name = fields.Char(string='Car', compute='_compute_car_display_name',store=True,readonly=True,depends=['brand_id', 'model_id', 'year'])
    identifier = fields.Char(string='Car Identifier', required=True, help="Unique identifier for the car", copy=False, readonly=True, default=lambda self: _('New'))
    partner_id = fields.Many2one('res.partner', string='Customer', required=True, ondelete='cascade', tracking=True)
    brand_id = fields.Many2one('car.brand', string='Brand', required=True, tracking=True)
    model_id = fields.Many2one('car.model', string='Car Model', required=True, domain="[('brand_id', '=', brand_id)]", tracking=True)
    engine_id = fields.Many2one('car.engine', string='Engine', tracking=True)
    # Year was previously a Selection with predefined values.
    # Keep it as a free input (Char) to allow manual/unknown years without setup.
    # Existing data remains intact since both Selection and Char store as varchar.
    year = fields.Char(string="Year", tracking=True)
    vin = fields.Char(string='VIN', size=17, tracking=True, copy=False,store=True)
    license_plate = fields.Image(string='Car Plate', help="Upload a photo of the Car Plate")
    notes = fields.Text(string='Notes', tracking=True)
    fuel_type = fields.Selection([('petrol', 'Petrol'),('diesel', 'Diesel'),('electric', 'Electric'),('hybrid', 'Hybrid')], string='Fuel Type', tracking=True)
    car_photo = fields.Image(string="Car Photo", help="Upload a photo of the car")
    vin_photo = fields.Image(string="VIN Number Photo", help="Upload a photo of the VIN number")
    display_format = fields.Char(string="Car Details", compute='_compute_display_format', store=True)
    
    @api.onchange('partner_id')
    def _onchange_partner_id_compute_sequence(self):
        if self.partner_id and not self.id:
            existing_cars = self.search([('partner_id', '=', self.partner_id.id)])
            max_sequence = max(existing_cars.mapped('sequence') or [0])
            self.sequence = max_sequence + 1

    @api.model_create_multi
    def create(self, vals_list):
        cars_by_partner = {}    
        for vals in vals_list:
            partner_id = vals.get('partner_id')
            if partner_id:
                if partner_id not in cars_by_partner:
                    cars_by_partner[partner_id] = []
                cars_by_partner[partner_id].append(vals)        
        for partner_id, partner_vals_list in cars_by_partner.items():
            existing_cars = self.search([('partner_id', '=', partner_id)])
            max_sequence = max(existing_cars.mapped('sequence') or [0])
            car_count = len(existing_cars)            
            for i, vals in enumerate(partner_vals_list):
                if vals.get('sequence', 0) <= 0:
                    vals['sequence'] = max_sequence + 1 + i
                vals['identifier'] = f"Car {car_count + 1 + i:02d}"    
        for vals in vals_list:
            if not vals.get('identifier'):
                vals['identifier'] = _('New')
            if 'vin' in vals and vals.get('vin'):
                vals['vin'] = vals['vin'].upper()
        new_cars = super().create(vals_list)        
        partners_to_resequence = new_cars.mapped('partner_id')
        if partners_to_resequence:
            self._resequence_cars_for_partners(partners_to_resequence)        
        for car in new_cars:
            if car.identifier == _('New'):
                car.identifier = f"Car {car.sequence:02d}"        
        return new_cars
        
    def write(self, vals):
        if 'vin' in vals and vals['vin']:
            vals['vin'] = vals['vin'].upper()
        if self.env.context.get('skip_resequence'):
            return super().write(vals)
        partners_to_resequence = self.mapped('partner_id')
        if 'partner_id' in vals:
            new_partner_id = vals.get('partner_id')
            if new_partner_id:
                partners_to_resequence |= self.env['res.partner'].browse(new_partner_id)            
        result = super().write(vals)
        if any(field in vals for field in ['brand_id', 'model_id', 'year']):
            self._compute_car_display_name()
        if partners_to_resequence:
            self._resequence_cars_for_partners(partners_to_resequence)            
        return result

    def unlink(self):
        affected_partners = self.mapped('partner_id')        
        res = super().unlink()        
        for partner in affected_partners:
            remaining_cars = self.search([('partner_id', '=', partner.id)], order='sequence asc')
            for i, car in enumerate(remaining_cars, start=1):
                self.env.cr.execute('UPDATE customer_car SET sequence = %s WHERE id = %s', (i, car.id))
        return res

    @api.depends('identifier', 'brand_id.name', 'model_id.name', 'year', 'fuel_type', 'vin')
    def _compute_display_format(self):
        for car in self:
            brand_model = f"{car.brand_id.name or ''} {car.model_id.name or ''}".strip()
            car_identifier = ''
            if car.identifier and car.identifier != 'New':
                car_identifier = f"[{car.identifier}]"
            parts = [
                car_identifier, f"[{brand_model}]" if brand_model else '',
                f"[{car.year or ''}]" if car.year else '',
                f"[{dict(car._fields['fuel_type'].selection).get(car.fuel_type) or ''}]" if car.fuel_type else '',
                f"[{car.vin or ''}]" if car.vin else ''
            ]
            car.display_format = ' '.join(filter(None, parts))

    @api.onchange('brand_id')
    def _onchange_brand_id(self):
        if self.model_id and self.model_id.brand_id != self.brand_id:
            self.model_id = False
        return {'domain': {'model_id': [('brand_id', '=', self.brand_id.id)] if self.brand_id else []}}

    @api.onchange('vin')
    def _onchange_vin(self):
        """
        Automatically populate the year field based on the 10th character of the VIN.
        Uses year_map for modern years and year_map2 for older years if year_map returns a future year.
        """
        if self.vin and len(self.vin) >= 10:
            vin_year_char = self.vin[9].upper()
            
            year_map = {
                'A': '2010', 'B': '2011', 'C': '2012', 'D': '2013', 'E': '2014',
                'F': '2015', 'G': '2016', 'H': '2017', 'J': '2018', 'K': '2019',
                'L': '2020', 'M': '2021', 'N': '2022', 'P': '2023', 'R': '2024',
                'S': '2025', 'T': '2026', 'V': '2027', 'W': '2028', 'X': '2029',
                'Y': '2030',
                '1': '2031', '2': '2032', '3': '2033', '4': '2034', '5': '2035',
                '6': '2036', '7': '2037', '8': '2038', '9': '2039',
            }

            year_map_old = {
                'A': '1980', 'B': '1981', 'C': '1982', 'D': '1983', 'E': '1984',
                'F': '1985', 'G': '1986', 'H': '1987', 'J': '1988', 'K': '1989',
                'L': '1990', 'M': '1991', 'N': '1992', 'P': '1993', 'R': '1994',
                'S': '1995', 'T': '1996', 'V': '1997', 'W': '1998', 'X': '1999',
                'Y': '2000',
                '1': '2001', '2': '2002', '3': '2003', '4': '2004', '5': '2005',
                '6': '2006', '7': '2007', '8': '2008', '9': '2009',
            }
            
            if vin_year_char in year_map:
                current_year = fields.Date.today().year
                year_new = int(year_map[vin_year_char])

                if year_new <= current_year:
                    self.year = str(year_new)
                elif vin_year_char in year_map_old:
                    self.year = year_map_old[vin_year_char]
                else:
                    self.year = False
            else:
                self.year = False
        elif self.vin:
            self.year = False

    @api.depends('brand_id.name', 'model_id.name', 'identifier')
    def _compute_car_display_name(self):
        for car in self:
            name_parts = []
            if car.brand_id:
                name_parts.append(car.brand_id.name)
            if car.model_id:
                name_parts.append(car.model_id.name)
            name = " ".join(name_parts)
            if name.strip():
                car.name = name
            else:
                car.name = car.identifier  
                  
    def name_get(self):
        result = []
        for car in self:
            name_parts = []
            if car.brand_id:
                name_parts.append(car.brand_id.name)
            if car.model_id:
                name_parts.append(car.model_id.name)
            name = " ".join(name_parts)
            if car.year:
                name = f"{name} ({car.year})"
            if not name.strip():
                name = car.name
                
            result.append((car.id, name))
        return result 

    def _resequence_cars_for_partners(self, partners):
        """
        A helper method to resequence cars for a given set of partners.
        This ensures sequences are always contiguous and start from 1.
        """
        for partner in partners:
            cars = self.search([('partner_id', '=', partner.id)], order='sequence, id')
            for i, car in enumerate(cars):
                if car.sequence != i + 1:
                    car.with_context(skip_resequence=True).write({'sequence': i + 1})

    @api.model
    def action_resequence_all_cars(self):
        """Server action to resequence all cars for all partners."""
        all_partners = self.env['res.partner'].search([('customer_car_ids', '!=', False)])
        self._resequence_cars_for_partners(all_partners)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('All customer cars have been resequenced successfully.'),
                'type': 'success',
                'sticky': False,
            }
        }                    