# -*- coding: utf-8 -*-
from odoo import models, fields, api


class ReportingTerms(models.Model):
    _name = 'reporting.terms'
    _description = 'Reporting Terms & Conditions'
    _order = 'name'

    name = fields.Char(string='Name', required=True)
    active = fields.Boolean(string='Active', default=True)

    type = fields.Selection([
        ('invoice', 'Invoice'),
        ('proposal', 'Proposal'),
    ], string='Type', required=True, default='invoice')

    content = fields.Html(string='Terms & Conditions', required=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)

        for record in records:
            if record.active:
                self.search([
                    ('id', '!=', record.id),
                    ('type', '=', record.type),
                    ('active', '=', True),
                ]).write({'active': False})

        return records

    def write(self, vals):
        result = super().write(vals)

        for record in self:
            if record.active:
                self.search([
                    ('id', '!=', record.id),
                    ('type', '=', record.type),
                    ('active', '=', True),
                ]).write({'active': False})

        return result