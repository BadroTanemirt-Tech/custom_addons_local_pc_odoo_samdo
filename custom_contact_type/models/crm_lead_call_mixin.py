from odoo import models, fields, api

class CRMLeadCallMixin(models.AbstractModel):
    _name = 'crm.lead.call.mixin'
    _description = 'CRM Lead Call Tracking Mixin'

    call_1_pressed_date = fields.Datetime(string='Call 1 Pressed Date', readonly=True, copy=False)
    call_2_pressed_date = fields.Datetime(string='Call 2 Pressed Date', readonly=True, copy=False)
    call_3_pressed_date = fields.Datetime(string='Call 3 Pressed Date', readonly=True, copy=False)
    call_1_done = fields.Boolean(string="Call 1 Done", default=False, copy=False)
    call_2_done = fields.Boolean(string="Call 2 Done", default=False, copy=False)
    call_3_done = fields.Boolean(string="Call 3 Done", default=False, copy=False)

    show_stage_buttons = fields.Boolean(string='Show Stage Buttons', compute='_compute_show_buttons', store=False)
    show_call_1_button = fields.Boolean(string="Show Call 1", compute='_compute_show_buttons', store=False)
    show_recall_1_button = fields.Boolean(string="Show Recall 1", compute='_compute_show_buttons', store=False)
    show_call_2_button = fields.Boolean(string="Show Call 2", compute='_compute_show_buttons', store=False)
    show_recall_2_button = fields.Boolean(string="Show Recall 2", compute='_compute_show_buttons', store=False)
    show_call_3_button = fields.Boolean(string="Show Call 3", compute='_compute_show_buttons', store=False)
    show_recall_3_button = fields.Boolean(string="Show Recall 3", compute='_compute_show_buttons', store=False)

    @api.depends('stage_id', 'call_1_done', 'call_2_done', 'call_3_done')
    def _compute_show_buttons(self):
        for lead in self:
            is_waiting = (lead.stage_id.name == 'Waiting for Response') if lead.stage_id else False
            lead.show_stage_buttons = is_waiting
            lead.show_call_1_button = is_waiting and not lead.call_1_done
            lead.show_recall_1_button = is_waiting and lead.call_1_done
            lead.show_call_2_button = is_waiting and not lead.call_2_done
            lead.show_recall_2_button = is_waiting and lead.call_2_done
            lead.show_call_3_button = is_waiting and not lead.call_3_done
            lead.show_recall_3_button = is_waiting and lead.call_3_done

    def action_call_1(self):
        self.ensure_one()
        new_state = not self.call_1_done
        self.write({'call_1_done': new_state, 'call_1_pressed_date': fields.Datetime.now() if new_state else False})
        return True

    def action_call_2(self):
        self.ensure_one()
        new_state = not self.call_2_done
        self.write({'call_2_done': new_state, 'call_2_pressed_date': fields.Datetime.now() if new_state else False})
        return True

    def action_call_3(self):
        self.ensure_one()
        new_state = not self.call_3_done
        self.write({'call_3_done': new_state, 'call_3_pressed_date': fields.Datetime.now() if new_state else False})
        return True