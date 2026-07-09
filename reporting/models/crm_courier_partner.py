# -*- coding: utf-8 -*-
from odoo import models, fields

class CrmCourierPartner(models.Model):
    _name = 'crm.courier.partner'
    _description = 'CRM Courier Partner'
    _order = 'name'

    name = fields.Char(string='Courier Partner Name', required=True)
    active = fields.Boolean(default=True)
