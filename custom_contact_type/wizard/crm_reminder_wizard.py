from odoo import models, fields, api, _

class CrmReminderWizard(models.TransientModel):
    _name = 'crm.reminder.wizard'
    _description = 'Schedule Reminder Wizard'

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True)
    reminder_step = fields.Integer(string="Reminder Step", required=True, readonly=True, help="Step 1 or 2")
    activity_type_id = fields.Many2one('mail.activity.type', string='Activity Type', required=True, domain="[('res_model', '=', 'crm.lead')]")
    summary = fields.Char(string='Summary', required=True)
    date_deadline = fields.Date(string='Due Date', required=True, default=fields.Date.context_today)
    user_id = fields.Many2one('res.users', string='Assigned to')
    vendor_ids = fields.Many2many(
        'vendor.list.names',
        'crm_reminder_wizard_vendor_rel',
        'wizard_id',
        'vendor_id',
        string='Vendors',
        help='Select one or more vendors for this reminder.'
    )
    note = fields.Text(string='Note')

    @api.model
    def default_get(self, fields):
        res = super(CrmReminderWizard, self).default_get(fields)
        if self.env.context.get('active_model') == 'crm.lead' and self.env.context.get('active_id'):
            res['lead_id'] = self.env.context.get('active_id')        
        if self.env.context.get('reminder_step'):
            step = self.env.context.get('reminder_step')
            res['reminder_step'] = step
            if step == 1:
                res['summary'] = _('Reminder 1: Follow-up')
            elif step == 2:
                res['summary'] = _('Reminder 2: Final Follow-up')            
            todo_activity = self.env['mail.activity.type'].search([('name', '=ilike', 'To Do')], limit=1)
            if not todo_activity:
                todo_activity = self.env['mail.activity.type'].search([('res_model', '=', 'crm.lead')], limit=1)            
            if todo_activity:
                res['activity_type_id'] = todo_activity.id                
                if todo_activity.default_user_id:
                    res['user_id'] = todo_activity.default_user_id.id
                else:
                    res['user_id'] = self.env.user.id            
            else:
                res['user_id'] = self.env.user.id
        return res

    def action_schedule_reminder(self):
        self.ensure_one()        
        self.env['mail.activity'].create({
            'activity_type_id': self.activity_type_id.id,
            'summary': self.summary,
            'note': self.note,
            'date_deadline': self.date_deadline,
            'user_id': self.user_id.id,
            'res_id': self.lead_id.id,
            'res_model_id': self.env['ir.model']._get(self.lead_id._name).id,
        })        
        update_vals = {}
        if self.reminder_step == 1:
            update_vals['vendor_reminder_1_pressed_date'] = fields.Datetime.now()
        elif self.reminder_step == 2:
            update_vals['vendor_reminder_2_pressed_date'] = fields.Datetime.now()
        if update_vals:
            self.lead_id.write(update_vals)            
        return {'type': 'ir.actions.act_window_close'}

    def action_schedule_and_mark_done(self):
        self.ensure_one()        
        new_activity = self.env['mail.activity'].create({
            'activity_type_id': self.activity_type_id.id,
            'summary': self.summary,
            'note': self.note,
            'date_deadline': self.date_deadline,
            'user_id': self.user_id.id,
            'res_id': self.lead_id.id,
            'res_model_id': self.env['ir.model']._get(self.lead_id._name).id,
        })
        new_activity.action_done()        
        update_vals = {}
        if self.reminder_step == 1:
            update_vals['vendor_reminder_1_pressed_date'] = fields.Datetime.now()
        elif self.reminder_step == 2:
            update_vals['vendor_reminder_2_pressed_date'] = fields.Datetime.now()
        if update_vals:
            self.lead_id.write(update_vals)            
        return {'type': 'ir.actions.act_window_close'}

    def action_done_and_schedule_next(self):
        self.ensure_one()
        
        new_activity = self.env['mail.activity'].create({
            'activity_type_id': self.activity_type_id.id,
            'summary': self.summary,
            'note': self.note,
            'date_deadline': self.date_deadline,
            'user_id': self.user_id.id,
            'res_id': self.lead_id.id,
            'res_model_id': self.env['ir.model']._get(self.lead_id._name).id,
        })
        new_activity.action_done()
        
        update_vals = {}
        if self.reminder_step == 1:
            update_vals['vendor_reminder_1_pressed_date'] = fields.Datetime.now()
        elif self.reminder_step == 2:
            update_vals['vendor_reminder_2_pressed_date'] = fields.Datetime.now()

        if update_vals:
            self.lead_id.write(update_vals)
            
        return {
            'type': 'ir.actions.act_window',
            'name': _('Schedule Activity'),
            'res_model': 'mail.activity.schedule',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_res_id': self.lead_id.id,
                'default_res_model': self.lead_id._name,
            }
        }