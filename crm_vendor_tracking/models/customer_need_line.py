from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class CustomerNeedLine(models.Model):
    _inherit = 'customer.need.line'
    _rec_name = 'display_name_custom'

    display_name_custom = fields.Char(
        string='Customer Need Display',
        compute='_compute_display_name_custom',
        store=True,
        readonly=True
    )

    @api.depends('sequence', 'car_brand_name', 'car_model_name', 'car_id', 'spare_name_id', 'spare_name')
    def _compute_display_name_custom(self):
        """Compute display name: N - Car - Spare Name"""
        for record in self:
            name_parts = []
            
            # Add sequence (N)
            if record.sequence:
                name_parts.append(str(record.sequence))
            
            # Add Car (Brand Model)
            if record.car_id:
                # Use stored related fields first (faster)
                if record.car_brand_name and record.car_model_name:
                    car_name = f"{record.car_brand_name} {record.car_model_name}".strip()
                elif record.car_brand_name:
                    car_name = record.car_brand_name
                elif record.car_model_name:
                    car_name = record.car_model_name
                # Fallback to car_id.name or display_name
                elif record.car_id.name:
                    car_name = record.car_id.name
                else:
                    car_name = record.car_id.display_name or ''
                
                if car_name:
                    name_parts.append(car_name)
            
            # Add Spare Name
            if record.spare_name_id and record.spare_name_id.name:
                name_parts.append(record.spare_name_id.name)
            elif record.spare_name:
                name_parts.append(record.spare_name)
            
            # Join with " - "
            if name_parts:
                record.display_name_custom = ' - '.join(name_parts)
            else:
                record.display_name_custom = f'Need-{record.id}'

    def name_get(self):
        """Override name_get to display: N - Car - Spare Name"""
        _logger.info(f"🔵 name_get called for {len(self)} records")
        result = []
        for record in self:
            # Use computed field if available, otherwise compute on the fly
            if hasattr(record, 'display_name_custom') and record.display_name_custom:
                display_name = record.display_name_custom
            else:
                name_parts = []
                
                # Add sequence (N)
                if record.sequence:
                    name_parts.append(str(record.sequence))
                
                # Add Car (Brand Model)
                if record.car_id:
                    if record.car_brand_name and record.car_model_name:
                        car_name = f"{record.car_brand_name} {record.car_model_name}".strip()
                    elif record.car_brand_name:
                        car_name = record.car_brand_name
                    elif record.car_model_name:
                        car_name = record.car_model_name
                    elif record.car_id.name:
                        car_name = record.car_id.name
                    else:
                        car_name = record.car_id.display_name or ''
                    
                    if car_name:
                        name_parts.append(car_name)
                
                # Add Spare Name
                if record.spare_name_id and record.spare_name_id.name:
                    name_parts.append(record.spare_name_id.name)
                elif record.spare_name:
                    name_parts.append(record.spare_name)
                
                # Join with " - "
                if name_parts:
                    display_name = ' - '.join(name_parts)
                else:
                    display_name = f'Need-{record.id}'
            
            result.append((record.id, display_name))
            _logger.info(f"  ✅ Record {record.id}: '{display_name}'")
        
        return result

