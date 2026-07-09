from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)


class CrmVendorTracking(models.Model):
    _name = 'crm.vendor.tracking'
    _description = 'CRM Vendor Tracking'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'sequence, contact_date desc, id desc'
    _sql_constraints = [
        ('unique_vendor_per_need', 'UNIQUE(customer_need_id, vendor_id)',
         'A vendor tracking record already exists for this customer need and vendor combination.')
    ]

    sequence = fields.Integer(
        string='Sequence',
        default=1,
        help="Gives the sequence order when displaying vendor tracking records"
    )
    lead_id = fields.Many2one(
        'crm.lead',
        string='Lead',
        required=True,
        ondelete='cascade',
        tracking=True
    )
    customer_need_id = fields.Many2one(
        'customer.need.line',
        string='Customer Need',
        required=True,
        ondelete='cascade',
        tracking=True,
        domain="[('lead_id', '=', lead_id)]"
    )
    vendor_id = fields.Many2one(
        'vendor.list.names',
        string='Vendor',
        required=True,
        ondelete='restrict',
        tracking=True
    )
    contacted_by_id = fields.Many2one(
        'res.users',
        string='Contacted By',
        default=lambda self: self.env.user,
        required=True,
        tracking=True
    )
    contact_date = fields.Date(
        string='Contact Date',
        default=fields.Date.today,
        required=True,
        tracking=True
    )
    response_status = fields.Selection(
        [
            ('responded', 'Responded'),
            ('no_response', 'No Response')
        ],
        string='Response Status',
        default='no_response',
        tracking=True
    )
    price_provided = fields.Boolean(
        string='Price Provided',
        default=False,
        tracking=True
    )
    vendor_price = fields.Float(
        string='Vendor Price',
        digits=(16, 2),
        tracking=True
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        related='lead_id.company_currency',
        readonly=True,
        store=True
    )
    availability_status = fields.Selection(
        [
            ('available', 'Available'),
            ('not_available', 'Not Available')
        ],
        string='Availability Status',
        tracking=True
    )
    outcome_status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('bought', 'Bought'),
            ('not_bought', 'Not Bought'),
            ('cancelled', 'Cancelled')
        ],
        string='Outcome Status',
        default='pending',
        tracking=True
    )
    notes = fields.Text(
        string='Notes',
        tracking=True
    )
    
    # Search fields
    global_search = fields.Char(
        string='Global Search',
        search='_search_global',
        store=False
    )

    @api.constrains('customer_need_id', 'vendor_id')
    def _check_unique_vendor_per_need(self):
        """Ensure one vendor per customer need"""
        for record in self:
            existing = self.search([
                ('customer_need_id', '=', record.customer_need_id.id),
                ('vendor_id', '=', record.vendor_id.id),
                ('id', '!=', record.id)
            ])
            if existing:
                raise ValidationError(
                    _('A vendor tracking record already exists for this customer need and vendor combination.')
                )

    @api.onchange('lead_id')
    def _onchange_lead_id(self):
        """Reset customer_need_id when lead changes"""
        if self.lead_id:
            # Filter customer needs to only show those from this lead
            return {'domain': {'customer_need_id': [('lead_id', '=', self.lead_id.id)]}}
        else:
            return {'domain': {'customer_need_id': []}}

    @api.onchange('price_provided')
    def _onchange_price_provided(self):
        """Clear vendor_price if price_provided is False"""
        if not self.price_provided:
            self.vendor_price = 0.0

    @api.constrains('price_provided', 'vendor_price')
    def _check_price_provided(self):
        """Ensure vendor_price is provided when price_provided is True"""
        for record in self:
            if record.price_provided and not record.vendor_price:
                raise ValidationError(
                    _('Vendor Price must be provided when Price Provided is checked.')
                )

    @api.model_create_multi
    def create(self, vals_list):
        """Auto-assign sequence if not provided"""
        for vals in vals_list:
            if 'sequence' not in vals or not vals.get('sequence'):
                lead_id = vals.get('lead_id')
                if lead_id:
                    # Get max sequence for this lead
                    max_seq = self.search([
                        ('lead_id', '=', lead_id)
                    ], order='sequence desc', limit=1)
                    vals['sequence'] = (max_seq.sequence + 1) if max_seq else 1
                else:
                    vals['sequence'] = 1
        return super().create(vals_list)
    
    def _search_global(self, operator, value):
        """Global search across Car, Spare Name, Reference, and Contact Date"""
        if not value:
            return [('id', 'in', [])]
        
        search_value = value.strip()
        if not search_value:
            return [('id', 'in', [])]
        
        try:
            # Search in Car (Brand, Model, VIN, etc.)
            car_domain = [
                '|', '|', '|',
                ('customer_need_id.car_id.brand_id.name', 'ilike', search_value),
                ('customer_need_id.car_id.model_id.name', 'ilike', search_value),
                ('customer_need_id.car_id.name', 'ilike', search_value),
                ('customer_need_id.car_id.vin', 'ilike', search_value),
            ]
            
            # Search in Spare Name
            spare_domain = [
                '|',
                ('customer_need_id.spare_name_id.name', 'ilike', search_value),
                ('customer_need_id.spare_name', 'ilike', search_value),
            ]
            
            # Search in Reference
            reference_domain = [
                ('customer_need_id.reference', 'ilike', search_value),
            ]
            
            # Search in Contact Date
            date_domain = [
                ('contact_date', 'ilike', search_value),
            ]
            
            # Combine all domains with OR
            domain = ['|', '|', '|'] + car_domain + spare_domain + reference_domain + date_domain
            return domain
        except Exception as e:
            _logger.error(f"Error in global search: {str(e)}")
            return [('id', 'in', [])]

