from odoo import models, api

class SparePartMasterNameV2Import(models.Model):
    _inherit = 'spare.part.master.name.v2'
    
    @api.model
    def load(self, fields, data):
        """Override load method to handle duplicates during import"""
        # Remove duplicates from import data
        seen_names = set()
        unique_data = []
        
        name_field_index = None
        if 'name' in fields:
            name_field_index = fields.index('name')
        
        for row in data:
            if name_field_index is not None and len(row) > name_field_index:
                name = row[name_field_index]
                if name and name.strip():
                    name = name.strip()
                    if name not in seen_names:
                        # Check if it already exists in database
                        existing = self.search([('name', '=', name)], limit=1)
                        if not existing:
                            seen_names.add(name)
                            row[name_field_index] = name  # Update with trimmed name
                            unique_data.append(row)
                    # Skip duplicates and existing records
                else:
                    unique_data.append(row)
            else:
                unique_data.append(row)
        
        return super().load(fields, unique_data)

class ProductImport(models.TransientModel):
    _inherit = 'base_import.import'
    
    def _get_fields_stockable(self, model_name):
        fields = super()._get_fields_stockable(model_name)
        if model_name == 'product.template':
            fields.extend([
                'master_name_id/id', 'master_name_id/name',
                'master_name_v2_id/id', 'master_name_v2_id/name'
            ])
        return fields