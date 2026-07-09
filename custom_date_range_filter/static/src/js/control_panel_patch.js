/** @odoo-module **/

import { ControlPanel } from "@web/search/control_panel/control_panel";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";

patch(ControlPanel.prototype, {
    setup() {
        super.setup(...arguments);
        this.actionService = useService("action");
    },
    
    openDateRangeWizard() {
        const currentModel = this.env.searchModel.resModel;
        
        this.actionService.doAction({
            type: 'ir.actions.act_window',
            name: 'Date range filter',
            res_model: 'date.range.wizard',
            view_mode: 'form',
            views: [[false, 'form']],
            target: 'new',
            context: {
                default_target_model: currentModel,
            }
        });
    }
});