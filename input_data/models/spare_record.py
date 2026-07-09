from odoo import models, fields, api

class SparePartsRecord(models.Model):
    _name = 'spare.parts.record'
    _description = 'Imported Spare Parts Record'
    _order = 'upload_date desc, id desc'

    # Raw Excel Data (Matches PDF Phase 1)
    order_no = fields.Char(string='Order N°', copy=False, readonly=True, default='New')
    ref = fields.Char(string='Reference (REF)', required=True, index=True)
    name = fields.Char(string='Spare Part Name')
    cost = fields.Float(string='Cost', digits=(16, 2))  
    price = fields.Float(string='Price', digits=(16, 2))
    vehicle_brand_char = fields.Char(string='Vehicle Brand')
    spare_part_brand_char = fields.Char(string='Spare Part Brand')

    # Vendor Fields
    vendor_id = fields.Many2one('vendor.list.names', string='Vendor Name', required=True, index=True)
    vendor_company_id = fields.Many2one(
        'vendor.company',
        related='vendor_id.company_id',
        store=True,
        string='Vendor Company',
        index=True
    )
    vendor_type = fields.Selection(related='vendor_id.vendor_type', store=True, string='Vendor Type')
    deals_in_dollar = fields.Boolean(related='vendor_id.deals_in_dollar', string='Deals in Dollar')
    location = fields.Char(related='vendor_id.location', store=True, string='Location')

    # Metadata (Matches PDF Phase 1: Types of Input Data)
    upload_date = fields.Date(string='Upload Date', default=fields.Date.context_today)
    file_id = fields.Many2one('spare.parts.input.file', string='Source File', ondelete='cascade')
    file_type = fields.Selection([
        ('vendor_list', 'Vendor List'),
        ('request_response', 'Request Response')
    ], string='File Type')

    request_sent_date = fields.Date(string='Request Sent Date')
    response_received_date = fields.Date(string='Response Received Date')

    times_searched = fields.Integer(string='Search Count', default=0)

    # Tracking metadata (Your extra requirement)
    uploaded_by = fields.Many2one(
        'res.users',
        string='Uploaded By',
        default=lambda self: self.env.user,
        readonly=True
    )
    last_updated_by = fields.Many2one(
        'res.users',
        string='Last Updated By',
        default=lambda self: self.env.user,
        readonly=True
    )
    last_update_date = fields.Datetime(
        string='Last Update Date',
        default=fields.Datetime.now,
        readonly=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals.setdefault('uploaded_by', self.env.user.id)
            vals.setdefault('last_updated_by', self.env.user.id)
            vals.setdefault('last_update_date', fields.Datetime.now())
            
            # 🟢 THIS IS THE MISSING LOGIC THAT ADDS 1, 2, 3... 🟢
            if not vals.get('order_no') or vals.get('order_no') == 'New':
                vals['order_no'] = self.env['ir.sequence'].next_by_code('spare.parts.record.seq') or 'New'
                
        return super().create(vals_list)

    def write(self, vals):
        vals['last_updated_by'] = self.env.user.id
        vals['last_update_date'] = fields.Datetime.now()
        return super().write(vals)