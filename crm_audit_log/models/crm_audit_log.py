# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import UserError
import json
import logging

_logger = logging.getLogger(__name__)


class CRMAuditLog(models.Model):
    _name = 'crm.audit.log'
    _description = 'CRM Audit Log'
    _order = 'date desc, id desc'
    _rec_name = 'display_name'

    # Record Information
    res_model = fields.Char(string='Model', required=True, index=True, readonly=True)
    res_id = fields.Integer(string='Record ID', required=True, index=True, readonly=True)
    record_name = fields.Char(string='Record Name', compute='_compute_record_name', store=True, readonly=True)
    
    # CRM Specific Fields (for easier understanding)
    opportunity_name = fields.Char(string='Opportunity Name', compute='_compute_crm_fields', store=True, readonly=True, help='اسم الفرصة')
    stage_name = fields.Char(string='Stage', compute='_compute_crm_fields', store=True, readonly=True, help='المرحلة الحالية')
    
    # Operation Information
    action_type = fields.Selection([
        ('create', 'Created'),
        ('write', 'Updated'),
        ('delete', 'Deleted'),
        ('read', 'Viewed'),
    ], string='Action Type', required=True, index=True, readonly=True)
    
    # User Information
    user_id = fields.Many2one('res.users', string='User', required=True, index=True, readonly=True, default=lambda self: self.env.user)
    date = fields.Datetime(string='Date', required=True, index=True, readonly=True, default=fields.Datetime.now)
    
    # Change Information
    field_changes = fields.Text(string='Field Changes', readonly=True, help='JSON format of changed fields')
    old_values = fields.Text(string='Old Values', readonly=True, help='JSON format of old values')
    new_values = fields.Text(string='New Values', readonly=True, help='JSON format of new values')
    changed_fields = fields.Char(string='Changed Fields', compute='_compute_changed_fields', store=True, readonly=True)
    
    # Additional Information
    description = fields.Text(string='Description', readonly=True)
    ip_address = fields.Char(string='IP Address', readonly=True)
    session_id = fields.Char(string='Session ID', readonly=True)
    
    # Computed
    display_name = fields.Char(string='Display Name', compute='_compute_display_name', store=True, readonly=True)
    
    @api.depends('res_model', 'res_id', 'action_type', 'user_id', 'date')
    def _compute_display_name(self):
        for record in self:
            action_labels = {
                'create': 'Created',
                'write': 'Updated',
                'delete': 'Deleted',
                'read': 'Viewed',
            }
            action_label = action_labels.get(record.action_type, record.action_type)
            record.display_name = f"{action_label} {record.record_name or f'{record.res_model} #{record.res_id}'} by {record.user_id.name or 'Unknown'} on {fields.Datetime.to_string(record.date)}"
    
    @api.depends('res_model', 'res_id')
    def _compute_record_name(self):
        for record in self:
            try:
                if record.res_model and record.res_id:
                    model = self.env.get(record.res_model)
                    if model:
                        rec = model.browse(record.res_id)
                        if rec.exists():
                            record.record_name = rec.display_name or rec.name or f"{record.res_model} #{record.res_id}"
                        else:
                            record.record_name = f"{record.res_model} #{record.res_id} (Deleted)"
                    else:
                        record.record_name = f"{record.res_model} #{record.res_id}"
                else:
                    record.record_name = False
            except Exception as e:
                _logger.warning(f"Error computing record_name for audit log {record.id}: {e}")
                record.record_name = f"{record.res_model} #{record.res_id}"
    
    @api.depends('field_changes')
    def _compute_changed_fields(self):
        for record in self:
            if record.field_changes:
                try:
                    changes = json.loads(record.field_changes)
                    if isinstance(changes, dict):
                        record.changed_fields = ', '.join(changes.keys())
                    else:
                        record.changed_fields = ''
                except (json.JSONDecodeError, TypeError):
                    record.changed_fields = ''
            else:
                record.changed_fields = ''
    
    @api.depends('res_model', 'res_id', 'new_values')
    def _compute_crm_fields(self):
        """Compute opportunity name and stage for CRM leads"""
        for record in self:
            record.opportunity_name = False
            record.stage_name = False
            
            if record.res_model == 'crm.lead' and record.res_id:
                try:
                    lead = self.env['crm.lead'].browse(record.res_id)
                    if lead.exists():
                        # Get opportunity name
                        record.opportunity_name = lead.name or False
                        
                        # Get stage name - try from new_values first (if it's a write operation)
                        if record.new_values and record.action_type == 'write':
                            try:
                                new_vals = json.loads(record.new_values) if isinstance(record.new_values, str) else record.new_values
                                if isinstance(new_vals, dict) and 'stage_id' in new_vals:
                                    stage_id = new_vals['stage_id']
                                    if isinstance(stage_id, list) and len(stage_id) > 0:
                                        stage_id = stage_id[0]
                                    if stage_id:
                                        stage = self.env['crm.stage'].browse(stage_id)
                                        if stage.exists():
                                            record.stage_name = stage.name
                            except Exception:
                                pass
                        
                        # If stage not found in new_values, get current stage
                        if not record.stage_name and lead.stage_id:
                            record.stage_name = lead.stage_id.name
                    else:
                        # Record deleted - try to get from old_values or new_values
                        if record.new_values:
                            try:
                                vals = json.loads(record.new_values) if isinstance(record.new_values, str) else record.new_values
                                if isinstance(vals, dict):
                                    if 'name' in vals:
                                        record.opportunity_name = vals['name']
                                    if 'stage_id' in vals:
                                        stage_id = vals['stage_id']
                                        if isinstance(stage_id, list) and len(stage_id) > 0:
                                            stage_id = stage_id[0]
                                        if stage_id:
                                            stage = self.env['crm.stage'].browse(stage_id)
                                            if stage.exists():
                                                record.stage_name = stage.name
                            except Exception:
                                pass
                except Exception as e:
                    _logger.warning(f"Error computing CRM fields for audit log {record.id}: {e}")
    
    def _get_record_url(self):
        """Get URL to view the record"""
        self.ensure_one()
        if self.res_model and self.res_id:
            return {
                'type': 'ir.actions.act_window',
                'name': self.record_name,
                'res_model': self.res_model,
                'res_id': self.res_id,
                'view_mode': 'form',
                'target': 'current',
            }
        return False
    
    def action_view_record(self):
        """Action to view the related record"""
        self.ensure_one()
        if not self.res_model or not self.res_id:
            raise UserError("Cannot view record: Invalid record information.")
        
        # Check if record still exists
        try:
            model = self.env.get(self.res_model)
            if model:
                record = model.browse(self.res_id)
                if record.exists():
                    return {
                        'type': 'ir.actions.act_window',
                        'name': self.record_name,
                        'res_model': self.res_model,
                        'res_id': self.res_id,
                        'view_mode': 'form',
                        'target': 'current',
                    }
        except Exception:
            pass
        
        raise UserError(f"Cannot view record: {self.record_name or f'{self.res_model} #{self.res_id}'} may have been deleted.")
    
    @api.model
    def create_log(self, res_model, res_id, action_type, field_changes=None, old_values=None, new_values=None, description=None, record_name=None, opportunity_name=None, stage_name=None):
        """Create an audit log entry"""
        try:
            current_user = self.env.user
            if current_user.login == 'odoobot' or 'odoobot' in (current_user.name or '').lower():
                _logger.debug(f"Skipping audit log for OdooBot action: {res_model} #{res_id} - {action_type}")
                return False
            
            # Validate required parameters
            if not res_model or not res_id or not action_type:
                _logger.warning(f"Invalid parameters for audit log: res_model={res_model}, res_id={res_id}, action_type={action_type}")
                return False
            
            # Get record name and CRM fields if not provided
            if not record_name or (res_model == 'crm.lead' and not opportunity_name):
                try:
                    model = self.env.get(res_model)
                    if model:
                        rec = model.browse(res_id)
                        if rec.exists():
                            record_name = record_name or rec.display_name or rec.name or f"{res_model} #{res_id}"
                            
                            # Get CRM specific fields
                            if res_model == 'crm.lead':
                                if not opportunity_name:
                                    opportunity_name = rec.name or False
                                if not stage_name and rec.stage_id:
                                    stage_name = rec.stage_id.name or False
                        else:
                            record_name = record_name or f"{res_model} #{res_id} (Deleted)"
                    else:
                        record_name = record_name or f"{res_model} #{res_id}"
                except Exception as e:
                    _logger.warning(f"Error getting record name for {res_model} #{res_id}: {e}")
                    record_name = record_name or f"{res_model} #{res_id}"
            
            # Get request information if available
            ip_address = None
            session_id = None
            
            try:
                from odoo import http
                request = http.request
                if request:
                    ip_address = request.httprequest.environ.get('REMOTE_ADDR')
                    session_id = request.session.session_id if hasattr(request, 'session') else None
            except (ImportError, AttributeError, RuntimeError):
                # Not in web context
                pass
            
            log_vals = {
                'res_model': res_model,
                'res_id': res_id,
                'action_type': action_type,
                'user_id': self.env.user.id,
                'date': fields.Datetime.now(),
                'description': description,
                'ip_address': ip_address,
                'session_id': session_id,
                'record_name': record_name,  # Set record_name directly
            }
            
            # Set CRM specific fields if provided (will be computed if not set)
            if res_model == 'crm.lead':
                if opportunity_name:
                    log_vals['opportunity_name'] = opportunity_name
                if stage_name:
                    log_vals['stage_name'] = stage_name
            
            if field_changes:
                try:
                    log_vals['field_changes'] = json.dumps(field_changes, default=str)
                except (TypeError, ValueError) as e:
                    _logger.warning(f"Error serializing field_changes: {e}")
            
            if old_values:
                try:
                    log_vals['old_values'] = json.dumps(old_values, default=str)
                except (TypeError, ValueError) as e:
                    _logger.warning(f"Error serializing old_values: {e}")
            
            if new_values:
                try:
                    log_vals['new_values'] = json.dumps(new_values, default=str)
                except (TypeError, ValueError) as e:
                    _logger.warning(f"Error serializing new_values: {e}")
            
            # Use sudo() to ensure we can create the log even if user doesn't have explicit write access
            # This is safe because audit logs are system-level records
            log_record = self.sudo().create(log_vals)
            _logger.debug(f"Created audit log entry #{log_record.id} for {res_model} #{res_id} - {action_type}")
            return log_record
            
        except Exception as e:
            _logger.error(f"Error creating audit log (res_model={res_model}, res_id={res_id}, action_type={action_type}): {e}", exc_info=True)
            return False

