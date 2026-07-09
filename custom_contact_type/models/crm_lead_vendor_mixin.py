from odoo import models, fields, api

class CRMLeadVendorMixin(models.AbstractModel):
    _name = 'crm.lead.vendor.mixin'
    _description = 'CRM Lead Vendor Mixin'

    first_vendor_id = fields.Many2one('vendor.list.names', string='First Vendor', compute='_compute_first_vendor_details', store=True)
    vendor_type = fields.Selection(related='first_vendor_id.vendor_type', string='Vendor Type', store=True, readonly=True)
    has_vendor_deals_in_dollar = fields.Boolean(string='Has Vendor Deals in Dollar', compute='_compute_has_vendor_deals_in_dollar', store=False)
    can_set_invoice = fields.Boolean(string="Can Set Invoice", compute='_compute_can_set_invoice')
    vendor_pricing_activity_created = fields.Boolean(string="Vendor Pricing Activity Created", default=False, copy=False)

    @api.depends('customer_need_line_ids.vendor_company_id')
    def _compute_first_vendor_details(self):
        for lead in self:
            if lead.customer_need_line_ids and lead.customer_need_line_ids[0].vendor_company_id:
                lead.first_vendor_id = lead.customer_need_line_ids[0].vendor_company_id
            else:
                lead.first_vendor_id = False

    @api.depends('customer_need_line_ids.vendor_company_id.deals_in_dollar')
    def _compute_has_vendor_deals_in_dollar(self):
        for lead in self:
            has_dollar_vendor = any(line.vendor_company_id and line.vendor_company_id.deals_in_dollar for line in lead.customer_need_line_ids)
            lead.has_vendor_deals_in_dollar = has_dollar_vendor

    @api.depends('customer_need_line_ids.vendor_company_id')
    def _compute_can_set_invoice(self):
        for lead in self:
            can_set = False
            if lead.customer_need_line_ids:
                for line in lead.customer_need_line_ids:
                    if (line.car_id and line.spare_name_id and line.epc and line.reference and 
                        line.quantity > 0 and line.cost > 0 and line.price > 0 and 
                        line.nature_of_the_part and line.vendor_company_id):
                        can_set = True
                        break
            lead.can_set_invoice = can_set

    @api.depends('first_vendor_id.brand_dealing')
    def _compute_vendor_brand_ids(self):
        for lead in self:
            lead.vendor_brand_ids = lead.first_vendor_id.brand_dealing