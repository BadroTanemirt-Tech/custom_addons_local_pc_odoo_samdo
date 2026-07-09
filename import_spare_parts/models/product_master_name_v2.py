from odoo import models, fields, api
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)
class SparePartMasterNameV2(models.Model):
    _name = 'spare.part.master.name.v2'
    _description = 'Approved Master Name V2 for Spare Parts'
    _order = 'name'
    _inherit = ['prefix.only.m2m.mixin', 'mail.thread', 'mail.activity.mixin']
    
    name = fields.Char(
        string='Approved Name V2',
        required=True,
        copy=False,
        index=True,
        tracking=True
    )
    
    _sql_constraints = [
        ('name_uniq', 'unique (name)', 'The master name V2 must be unique!')
    ]
    
    @api.model
    def _get_or_create_master_name_v2(self, name):
        """Get existing master name V2 or create new one if it doesn't exist"""
        if not name or not name.strip():
            return False
            
        name = name.strip()
        existing = self.search([('name', '=', name)], limit=1)
        
        if existing:
            return existing
        
        try:
            return self.create({'name': name})
        except Exception as e:
            _logger.warning(f"Could not create master name V2 '{name}': {e}")
            # Try to find it again in case it was created by another process
            existing = self.search([('name', '=', name)], limit=1)
            return existing if existing else False
    
    @api.model_create_multi
    def create(self, vals_list):
        # Remove duplicates from the current batch
        unique_vals = {}
        for vals in vals_list:
            if 'name' in vals and vals['name']:
                name = vals['name'].strip()
                if name not in unique_vals:
                    vals['name'] = name
                    unique_vals[name] = vals
        
        # Filter out names that already exist in database
        final_vals = []
        for name, vals in unique_vals.items():
            existing = self.search([('name', '=', name)], limit=1)
            if not existing:
                final_vals.append(vals)
        
        if not final_vals:
            return self.env['spare.part.master.name.v2']
            
        return super().create(final_vals)
    
    @api.model_create_multi  
    def create_original(self, vals_list):
        for vals in vals_list:
            if 'name' in vals:
                vals['name'] = vals['name'].strip()
        return super().create_original(vals_list)
    
    def write(self, vals):
        if 'name' in vals:
            vals['name'] = vals['name'].strip()
        return super().write(vals)