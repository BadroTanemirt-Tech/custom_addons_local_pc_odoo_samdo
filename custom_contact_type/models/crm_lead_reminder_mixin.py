from odoo import models, fields, api, _
import logging

_logger = logging.getLogger(__name__)


class CRMLeadReminderMixin(models.AbstractModel):
    """Vendor reminder logic for CRM leads"""
    _name = 'crm.lead.reminder.mixin'
    _description = 'CRM Lead Reminder Mixin'

    # ==================== VENDOR REMINDER FIELDS ====================
    vendor_reminder_1_pressed_date = fields.Datetime(string='Reminder 1 Pressed Date', readonly=True, copy=False)
    vendor_reminder_2_pressed_date = fields.Datetime(string='Reminder 2 Pressed Date', readonly=True, copy=False)
    vendor_reminder_1_activity_done = fields.Boolean(string='Reminder 1 Activity Done', default=False, copy=False)
    show_vendor_reminder_1 = fields.Boolean(string="Show Reminder 1", compute='_compute_vendor_reminder_buttons')
    show_vendor_reminder_1_locked = fields.Boolean(string="Show Reminder 1 Locked", compute='_compute_vendor_reminder_buttons')
    show_vendor_reminder_2 = fields.Boolean(string="Show Reminder 2", compute='_compute_vendor_reminder_buttons')
    show_vendor_reminder_2_locked = fields.Boolean(string="Show Reminder 2 Locked", compute='_compute_vendor_reminder_buttons')

    # ==================== VENDOR REMINDER ====================

    @api.depends('stage_id', 'vendor_reminder_1_pressed_date', 'vendor_reminder_2_pressed_date', 'vendor_reminder_1_activity_done')
    def _compute_vendor_reminder_buttons(self):
        """Compute visibility of vendor reminder buttons"""
        vendor_sourcing_stage = self.env['crm.stage'].search([('name', '=', 'Vendor Sourcing')], limit=1)
        
        for lead in self:
            lead.show_vendor_reminder_1 = False
            lead.show_vendor_reminder_1_locked = False
            lead.show_vendor_reminder_2 = False
            lead.show_vendor_reminder_2_locked = False
            
            if not vendor_sourcing_stage or lead.stage_id != vendor_sourcing_stage:
                continue
            
            if not lead.vendor_reminder_1_pressed_date:
                lead.show_vendor_reminder_1 = True
            elif lead.vendor_reminder_1_pressed_date and not lead.vendor_reminder_2_pressed_date:
                if lead.vendor_reminder_1_activity_done:
                    lead.show_vendor_reminder_1_locked = True
                    lead.show_vendor_reminder_2 = True
                else:
                    lead.show_vendor_reminder_1_locked = True
            elif lead.vendor_reminder_1_pressed_date and lead.vendor_reminder_2_pressed_date:
                lead.show_vendor_reminder_2_locked = True

    def action_cancel_vendor_reminder_1(self):
        """Reset first reminder"""
        self.ensure_one()
        self.write({
            'vendor_reminder_1_pressed_date': False,
            'vendor_reminder_1_activity_done': False
        })

    def action_cancel_vendor_reminder_2(self):
        """Reset second reminder"""
        self.ensure_one()
        self.write({
            'vendor_reminder_2_pressed_date': False
        })
