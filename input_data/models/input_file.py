import logging
from odoo import models, fields, api

_logger = logging.getLogger(__name__)

class SparePartsInputFile(models.Model):
    _name = 'spare.parts.input.file'
    _description = 'Spare Parts Input Data File'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    # ── METADATA FIELDS ──
    name = fields.Char(string='Description', required=True, tracking=True)
    vendor_id = fields.Many2one('vendor.list.names', string='Vendor', required=True, tracking=True)
    vendor_company_id = fields.Many2one('vendor.company', related='vendor_id.company_id', store=True, string='Vendor Company')
    
    vendor_type = fields.Selection(related='vendor_id.vendor_type', string='Vendor Type')
    deals_in_dollar = fields.Boolean(related='vendor_id.deals_in_dollar', string='Deals in Dollar')
    location = fields.Char(related='vendor_id.location', string='Location')
    contact = fields.Char(related='vendor_id.contact', string='Contact')
    whatsapp = fields.Char(related='vendor_id.whatsapp', string='WhatsApp')
    email = fields.Char(related='vendor_id.email', string='Email')

    file_type = fields.Selection([
        ('vendor_list', 'Vendor List'),
        ('request_response', 'Request Response')
    ], string='File Type', required=True, default='vendor_list', tracking=True)
    
    upload_date = fields.Date(string='Upload Date', default=fields.Date.context_today)
    request_sent_date = fields.Date(string='Request Sent Date')
    response_received_date = fields.Date(string='Response Received Date')
    
    # 🟢 CHANGED: Removed required=True because the Native Importer will upload the file 🟢
    file = fields.Binary(string='Archive File (Optional)')
    file_name = fields.Char(string='File Name')
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('imported', 'Imported'),
        ('error', 'Error')
    ], string='Status', default='draft', tracking=True)

    record_ids = fields.One2many('spare.parts.record', 'file_id', string='Imported Records')
    imported_count = fields.Integer(string='Imported Count', compute='_compute_imported_count')

    @api.depends('record_ids')
    def _compute_imported_count(self):
        for rec in self:
            rec.imported_count = len(rec.record_ids)

    # ── TELEPORT TO NATIVE IMPORTER ──
    def action_import_excel(self):
        self.ensure_one()
        # This opens the visual screen your manager wants, while passing the Vendor automatically!
        return {
            'type': 'ir.actions.client',
            'tag': 'import',
            'params': {
                'model': 'spare.parts.record',
                'context': {
                    'default_vendor_id': self.vendor_id.id,
                    'default_file_id': self.id,
                    'default_file_type': self.file_type,
                    'default_upload_date': self.upload_date,
                    'default_request_sent_date': self.request_sent_date,
                    'default_response_received_date': self.response_received_date,
                }
            }
        }