# -*- coding: utf-8 -*-
from odoo import models, fields, api
import logging

_logger = logging.getLogger(__name__)


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    def _get_tracked_fields(self):
        """Get fields to track for audit log"""
        tracked_fields = [
            'name', 'partner_id', 'user_id', 'team_id', 'stage_id', 
            'probability', 'expected_revenue', 'date_deadline',
            'type', 'active', 'email_from', 'phone', 'mobile',
            'description', 'tag_ids', 'priority', 'lost_reason_id',
            'vendor_reminder_1_pressed_date', 'vendor_reminder_2_pressed_date',
        ]
        return tracked_fields

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to log creation"""
        records = super(CRMLead, self).create(vals_list)
        
        # Create audit logs
        for record in records:
            try:
                # Prepare basic information for logging
                description = f"Created opportunity/lead: {record.name or 'New'}"
                
                # Get new values - only track important fields to avoid issues
                new_values = {}
                tracked_fields = self._get_tracked_fields()
                for field in tracked_fields:
                    if field in record._fields:
                        try:
                            field_value = record[field]
                            # Handle different field types
                            if hasattr(field_value, 'ids'):
                                new_values[field] = field_value.ids
                            elif hasattr(field_value, 'id'):
                                new_values[field] = field_value.id
                            else:
                                new_values[field] = field_value
                        except Exception:
                            pass
                
                # Create audit log entry with record name and CRM fields
                log_result = self.env['crm.audit.log'].create_log(
                    res_model='crm.lead',
                    res_id=record.id,
                    action_type='create',
                    new_values=new_values if new_values else None,
                    description=description,
                    record_name=record.name or f"Opportunity #{record.id}",
                    opportunity_name=record.name or False,
                    stage_name=record.stage_id.name if record.stage_id else False
                )
                
                if not log_result:
                    _logger.warning(f"Failed to create audit log for crm.lead #{record.id}")
                else:
                    _logger.debug(f"Created audit log for crm.lead #{record.id}")
                    
            except Exception as e:
                _logger.error(f"Error creating audit log for create (lead #{record.id if record else 'unknown'}): {e}", exc_info=True)
        
        return records

    def write(self, vals):
        """Override write to log updates"""
        # Get old values before write
        old_values = {}
        tracked_fields = self._get_tracked_fields()
        
        for record in self:
            record_old_values = {}
            for field in tracked_fields:
                if field in vals:
                    try:
                        if field in record._fields:
                            field_value = record[field]
                            # Handle different field types
                            if hasattr(field_value, 'ids'):
                                record_old_values[field] = field_value.ids
                            elif hasattr(field_value, 'id'):
                                record_old_values[field] = field_value.id
                            else:
                                record_old_values[field] = field_value
                    except Exception:
                        pass
            if record_old_values:
                old_values[record.id] = record_old_values
        
        # Perform write
        result = super(CRMLead, self).write(vals)
        
        # Create audit logs after write
        for record in self:
            try:
                # Get new values
                new_values = {}
                for field in tracked_fields:
                    if field in vals:
                        try:
                            if field in record._fields:
                                field_value = record[field]
                                if hasattr(field_value, 'ids'):
                                    new_values[field] = field_value.ids
                                elif hasattr(field_value, 'id'):
                                    new_values[field] = field_value.id
                                else:
                                    new_values[field] = field_value
                        except Exception:
                            pass
                
                if new_values or old_values.get(record.id):
                    # Prepare field changes
                    field_changes = {}
                    record_old_values = old_values.get(record.id, {})
                    for field in record_old_values:
                        if field in new_values and record_old_values[field] != new_values[field]:
                            field_changes[field] = {
                                'old': record_old_values[field],
                                'new': new_values[field]
                            }
                    
                    # Prepare description
                    description = None
                    
                    # Check for special button actions
                    if 'vendor_reminder_1_pressed_date' in vals and vals.get('vendor_reminder_1_pressed_date'):
                        description = "Pressed Reminder 01 button"
                    elif 'vendor_reminder_2_pressed_date' in vals and vals.get('vendor_reminder_2_pressed_date'):
                        description = "Pressed Reminder 02 button"
                    elif field_changes:
                        changed_fields = list(field_changes.keys())
                        description = f"Updated fields: {', '.join(changed_fields)}"
                    
                    # Get stage name - check if stage_id was changed
                    stage_name = None
                    if 'stage_id' in new_values:
                        stage_id = new_values['stage_id']
                        if isinstance(stage_id, list) and len(stage_id) > 0:
                            stage_id = stage_id[0]
                        if stage_id:
                            stage = self.env['crm.stage'].browse(stage_id)
                            if stage.exists():
                                stage_name = stage.name
                    if not stage_name and record.stage_id:
                        stage_name = record.stage_id.name
                    
                    self.env['crm.audit.log'].create_log(
                        res_model='crm.lead',
                        res_id=record.id,
                        action_type='write',
                        field_changes=field_changes if field_changes else None,
                        old_values=record_old_values,
                        new_values=new_values,
                        description=description,
                        record_name=record.name or f"Opportunity #{record.id}",
                        opportunity_name=record.name or False,
                        stage_name=stage_name
                    )
            except Exception as e:
                _logger.error(f"Error creating audit log for write: {e}")
        
        return result

    def unlink(self):
        """Override unlink to log deletion"""
        # Get record information before deletion
        records_info = []
        for record in self:
            records_info.append({
                'id': record.id,
                'name': record.name,
                'model': 'crm.lead',
            })
        
        # Perform deletion
        result = super(CRMLead, self).unlink()
        
        # Create audit logs after deletion
        for record_info in records_info:
            try:
                self.env['crm.audit.log'].create_log(
                    res_model=record_info['model'],
                    res_id=record_info['id'],
                    action_type='delete',
                    description=f"Deleted opportunity/lead: {record_info['name'] or 'Unknown'}",
                    record_name=record_info['name'] or f"Opportunity #{record_info['id']}",
                    opportunity_name=record_info['name'] or False,
                    stage_name=False  # Can't get stage for deleted record
                )
            except Exception as e:
                _logger.error(f"Error creating audit log for delete: {e}")
        
        return result

    def read(self, fields=None, load='_classic_read'):
        """Override read to log access (optional - can be disabled for performance)"""
        result = super(CRMLead, self).read(fields, load)
        
        # Only log read if explicitly enabled via context to avoid performance issues
        if self.env.context.get('crm_audit_log_read', False):
            for record_data in result:
                try:
                    self.env['crm.audit.log'].create_log(
                        res_model='crm.lead',
                        res_id=record_data.get('id'),
                        action_type='read',
                        description=f"Viewed opportunity/lead: {record_data.get('name', 'Unknown')}"
                    )
                except Exception as e:
                    _logger.error(f"Error creating audit log for read: {e}")
        
        return result

