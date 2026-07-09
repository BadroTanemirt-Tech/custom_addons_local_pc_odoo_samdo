from odoo import models, fields, api, _
from odoo.exceptions import ValidationError
import logging

_logger = logging.getLogger(__name__)

class ProductTemplate(models.Model):
    _inherit = 'product.template'
    
    master_name_id = fields.Many2one(
        'spare.part.master.name',
        string='Approved Name',
        help="Select the official name for this spare part from the approved list.",
        index=True
    )
    
    master_name_v2_id = fields.Many2one(
        'spare.part.master.name.v2',
        string='Approved Name V2',
        help="Select the official name V2 for this spare part from the approved list.",
        index=True
    )
    
    name = fields.Char(
        string="Product Name",
        compute='_compute_product_name',
        inverse='_inverse_product_name',
        store=True,
        required=True,
        index=True
    )
    
    @api.depends('master_name_id', 'master_name_v2_id')
    def _compute_product_name(self):
        for product in self:
            if product.master_name_v2_id:
                product.name = product.master_name_v2_id.name
            elif product.master_name_id:
                product.name = product.master_name_id.name
            elif not product.name:
                product.name = False
    
    def _inverse_product_name(self):
        for product in self:
            if product.name and not product.master_name_id and not product.master_name_v2_id:
                # First try to find in V2
                master_name_v2 = self.env['spare.part.master.name.v2'].search(
                    [('name', '=ilike', product.name.strip())], 
                    limit=1
                )
                if master_name_v2:
                    product.master_name_v2_id = master_name_v2
                    return
                
                # Then try to find in V1
                master_name = self.env['spare.part.master.name'].search(
                    [('name', '=ilike', product.name.strip())], 
                    limit=1
                )
                if master_name:
                    product.master_name_id = master_name
    
    @api.constrains('name', 'master_name_id', 'master_name_v2_id')
    def _check_name_consistency(self):
        for product in self:
            if product.master_name_v2_id and product.name != product.master_name_v2_id.name:
                raise ValidationError(_(
                    "Product name must match the approved master name V2."
                ))
            elif product.master_name_id and product.name != product.master_name_id.name:
                raise ValidationError(_(
                    "Product name must match the approved master name."
                ))
    
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' in vals and vals.get('name') and 'master_name_id' not in vals and 'master_name_v2_id' not in vals:
                name = vals['name'].strip()
                
                # First try to find in V2
                master_name_v2 = self.env['spare.part.master.name.v2'].search(
                    [('name', '=ilike', name)], 
                    limit=1
                )
                if master_name_v2:
                    vals['master_name_v2_id'] = master_name_v2.id
                    vals['name'] = master_name_v2.name
                    continue
                
                # Then try to find in V1
                master_name = self.env['spare.part.master.name'].search(
                    [('name', '=ilike', name)], 
                    limit=1
                )
                if not master_name:
                    try:
                        master_name = self.env['spare.part.master.name'].create({
                            'name': name
                        })
                        _logger.info(f"Created new master name: {name}")
                    except Exception as e:
                        _logger.warning(f"Could not create master name '{name}': {e}")
                        # Try to find it again in case it was created by another process
                        master_name = self.env['spare.part.master.name'].search(
                            [('name', '=ilike', name)], 
                            limit=1
                        )
                
                if master_name:
                    vals['master_name_id'] = master_name.id
                    vals['name'] = master_name.name
        
        return super().create(vals_list)
    
    def write(self, vals):
        if 'name' in vals and vals.get('name') and 'master_name_id' not in vals and 'master_name_v2_id' not in vals:
            name = vals['name'].strip()
            
            # First try to find in V2
            master_name_v2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(name)
            if master_name_v2:
                vals['master_name_v2_id'] = master_name_v2.id
                vals['name'] = master_name_v2.name
                # Clear V1 if V2 is set
                vals['master_name_id'] = False
            else:
                # Then try to find in V1
                master_name = self.env['spare.part.master.name'].search(
                    [('name', '=ilike', name)], 
                    limit=1
                )
                if not master_name:
                    try:
                        master_name = self.env['spare.part.master.name'].create({
                            'name': name
                        })
                        _logger.info(f"Created new master name: {name}")
                    except Exception as e:
                        _logger.warning(f"Could not create master name '{name}': {e}")
                        # Try to find it again
                        master_name = self.env['spare.part.master.name'].search(
                            [('name', '=ilike', name)], 
                            limit=1
                        )
                
                if master_name:
                    vals['master_name_id'] = master_name.id
                    vals['name'] = master_name.name
                    # Clear V2 if V1 is set
                    vals['master_name_v2_id'] = False        
        # Handle mutual exclusivity
        if 'master_name_v2_id' in vals and vals['master_name_v2_id']:
            vals['master_name_id'] = False
        elif 'master_name_id' in vals and vals['master_name_id']:
            vals['master_name_v2_id'] = False        
        if 'master_name_v2_id' in vals and not vals['master_name_v2_id'] and 'master_name_id' not in vals:
            vals['name'] = False
        elif 'master_name_id' in vals and not vals['master_name_id'] and 'master_name_v2_id' not in vals:
            vals['name'] = False        
        return super().write(vals)
    
    @api.onchange('master_name_id', 'master_name_v2_id')
    def _onchange_master_name(self):
        if self.master_name_v2_id:
            self.name = self.master_name_v2_id.name
            self.master_name_id = False
        elif self.master_name_id:
            self.name = self.master_name_id.name
            self.master_name_v2_id = False
        else:
            self.name = False    
    
    @api.onchange('master_name_v2_id')
    def _onchange_master_name_v2_id(self):
        if self.master_name_v2_id:
            self.name = self.master_name_v2_id.name
            self.master_name_id = False
    
    @api.onchange('master_name_id')
    def _onchange_master_name_id(self):
        if self.master_name_id:
            self.name = self.master_name_id.name
            self.master_name_v2_id = False