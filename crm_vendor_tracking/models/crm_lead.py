from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    vendor_tracking_ids = fields.One2many(
        'crm.vendor.tracking',
        'lead_id',
        string='Vendor Tracking'
    )

