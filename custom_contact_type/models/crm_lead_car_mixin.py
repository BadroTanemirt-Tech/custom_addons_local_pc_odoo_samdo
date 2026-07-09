from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)


class CRMLeadCarMixin(models.AbstractModel):
    """Car details and display logic for CRM leads"""
    _name = 'crm.lead.car.mixin'
    _description = 'CRM Lead Car Mixin'

    # ==================== CUSTOMER NEEDS ====================
    last_need_sequence = fields.Integer(string="Last Need Sequence", default=0, copy=False)
    customer_need_line_ids = fields.One2many('customer.need.line', 'lead_id', string='Customer Needs',copy=True)
    
    # ==================== CAR FIELDS ====================
    car_display_name = fields.Char(string="Car Name", compute='_compute_car_details', store=False, readonly=True)
    car_brand_id = fields.Many2one('car.brand', string="Car Brand", compute='_compute_car_details', store=False, readonly=True)
    car_model_id = fields.Many2one('car.model', string="Car Model", compute='_compute_car_details', store=False, readonly=True)
    car_engine_id = fields.Many2one('car.engine', string="Engine", compute='_compute_car_details', store=False, readonly=True)
    car_fuel_type = fields.Selection(
        [('petrol', 'Petrol'), ('diesel', 'Diesel'), ('electric', 'Electric'), ('hybrid', 'Hybrid')],
        string="Fuel Type",
        compute='_compute_car_details',
        store=False
    )
    car_vin_display = fields.Char(string="VIN/CHASSIS", compute='_compute_car_vin_display', store=True, readonly=True)
    car_year_display = fields.Char(string="Year", compute='_compute_car_details', store=False, readonly=True)
    car_license_plate_display = fields.Char(string="Car Plate", compute='_compute_car_details', store=False, readonly=True)
    customer_car_notes = fields.Text(string="Car Notes", related='selected_customer_car_id.notes', readonly=False)
    car_image_display = fields.Image(string="Car Photo", compute='_compute_car_details', store=False, readonly=True)
    vin_image_display = fields.Image(string="VIN Photo", compute='_compute_car_details', store=False, readonly=True)
    
    selected_customer_car_id = fields.Many2one('customer.car', string='Customer Car', domain="[('partner_id', '=?', partner_id)]")
    car_id = fields.Many2one('customer.car', string='Customer Car Old', compute='_compute_car_id', store=True)

    # ==================== FIRST NEED CAR FIELDS ====================
    first_need_car_display = fields.Char(string="First Car", compute='_compute_first_need_car_details')
    first_need_car_brand_logo = fields.Binary(string="First Car Brand Logo", compute='_compute_first_need_car_details')
    first_car_brand_id = fields.Many2one('car.brand', string='First Car Brand', compute='_compute_first_need_details', store=True, readonly=True)
    first_car_model_id = fields.Many2one('car.model', string='First Car Model', compute='_compute_first_need_details', store=True, readonly=True)
    first_car_year = fields.Char(string='First Car Year', compute='_compute_first_need_details', store=True, readonly=True)
    first_spare_name = fields.Char(string='First Spare Name', compute='_compute_first_need_details', store=True, readonly=True)
    first_reference = fields.Char(string='First Reference', compute='_compute_first_need_details', store=True, readonly=True)
    first_nature_of_the_part = fields.Selection(
        related='customer_need_line_ids.nature_of_the_part',
        string='First Nature of the Part',
        store=True,
        readonly=True
    )

    # ==================== CAR DETAILS & DISPLAY ====================

    @api.depends('selected_customer_car_id')
    def _compute_car_id(self):
        """Set car_id based on selected_customer_car_id"""
        for lead in self:
            lead.car_id = lead.selected_customer_car_id

    @api.depends('selected_customer_car_id')
    def _compute_car_details(self):
        """Compute car display fields from selected car"""
        for lead in self:
            if lead.selected_customer_car_id:
                car = lead.selected_customer_car_id
                lead.car_display_name = car.name_get()[0][1] if car.name_get() else car.name
                lead.car_brand_id = car.brand_id.id if car.brand_id else False
                lead.car_model_id = car.model_id.id if car.model_id else False
                lead.car_engine_id = car.engine_id.id if car.engine_id else False
                lead.car_fuel_type = car.fuel_type
                lead.car_year_display = car.year
                lead.car_license_plate_display = car.license_plate
                lead.car_image_display = car.car_photo
                lead.vin_image_display = car.vin_photo
            else:
                lead.car_display_name = False
                lead.car_brand_id = False
                lead.car_model_id = False
                lead.car_engine_id = False
                lead.car_fuel_type = False
                lead.car_year_display = False
                lead.car_license_plate_display = False
                lead.car_image_display = False
                lead.vin_image_display = False

    @api.depends('selected_customer_car_id.vin')
    def _compute_car_vin_display(self):
        """Compute VIN display from selected car"""
        for lead in self:
            if lead.selected_customer_car_id and lead.selected_customer_car_id.vin:
                lead.car_vin_display = lead.selected_customer_car_id.vin
            else:
                lead.car_vin_display = False

    @api.depends('customer_need_line_ids', 'customer_need_line_ids.car_id.brand_id', 'customer_need_line_ids.car_id.model_id')
    def _compute_first_need_car_details(self):
        """Compute first need car details"""
        for lead in self:
            lead.first_need_car_display = False
            lead.first_need_car_brand_logo = False
            if lead.customer_need_line_ids:
                first_line = lead.customer_need_line_ids[0]
                if first_line.car_id:
                    lead.first_need_car_display = f"{first_line.car_id.brand_id.name or ''} {first_line.car_id.model_id.name or ''}".strip()
                    brand = first_line.car_id.brand_id
                    lead.first_need_car_brand_logo = brand.logo_display if brand and hasattr(brand, 'logo_display') else (brand.logo if brand and hasattr(brand, 'logo') else False)

    @api.depends('customer_need_line_ids.car_id.brand_id', 'customer_need_line_ids.car_id.model_id', 'customer_need_line_ids.car_id.year', 'customer_need_line_ids.spare_name_id.name', 'customer_need_line_ids.reference')
    def _compute_first_need_details(self):
        """Compute first need details including multi-car logic"""
        for lead in self:
            if not lead.customer_need_line_ids:
                lead.first_car_brand_id = False
                lead.first_car_model_id = False
                lead.first_car_year = False
                lead.first_spare_name = False
                lead.first_reference = False
                continue
            lines = lead.customer_need_line_ids
            need_cars = lines.mapped('car_id').filtered(lambda c: c)
            first_line = lines[0]
            lead.first_spare_name = first_line.spare_name_id.name
            lead.first_reference = first_line._get_reference_string() if hasattr(first_line, '_get_reference_string') else (first_line.reference_text or (first_line.reference and getattr(first_line.reference, 'display_name', False)))
            if len(need_cars) > 1:
                lead.first_car_brand_id = False
                lead.first_car_model_id = False
                lead.first_car_year = 'N/A'
            elif len(need_cars) == 1:
                car = need_cars[0]
                lead.first_car_brand_id = car.brand_id
                lead.first_car_model_id = car.model_id
                lead.first_car_year = car.year
            else:
                lead.first_car_brand_id = first_line.car_id.brand_id if first_line.car_id else False
                lead.first_car_model_id = first_line.car_id.model_id if first_line.car_id else False
                lead.first_car_year = first_line.car_id.year if first_line.car_id else False
