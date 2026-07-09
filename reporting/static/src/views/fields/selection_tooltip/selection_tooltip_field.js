/** @odoo-module **/

import { registry } from "@web/core/registry";
import { SelectionField, selectionField } from "@web/views/fields/selection/selection_field";
import { Component } from "@odoo/owl";

export class SelectionTooltipField extends Component {
    static template = "reporting.SelectionTooltipField";
    static components = { SelectionField };
}

export const selectionTooltipField = {
    ...selectionField,
    component: SelectionTooltipField,
};

registry.category("fields").add("selection_tooltip", selectionTooltipField);
