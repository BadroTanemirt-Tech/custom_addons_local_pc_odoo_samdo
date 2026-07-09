/** @odoo-module **/

import { Dialog } from "@web/core/dialog/dialog";
import { Component, useState } from "@odoo/owl";

export class CustomDateRangeDialog extends Component {
    static template = "invoice_management.CustomDateRangeDialog";
    static components = { Dialog };
    static props = {
        close: Function,
        onApply: Function,
    };

    setup() {
        this.state = useState({
            dateFrom: "",
            dateTo: "",
            error: "",
        });
    }

    onApply() {
        const { dateFrom, dateTo } = this.state;

        if (!dateFrom || !dateTo) {
            this.state.error = "Both dates are required.";
            return;
        }
        if (dateFrom > dateTo) {
            this.state.error = "\"From\" date must be before \"To\" date.";
            return;
        }

        this.props.onApply({ dateFrom, dateTo });
        this.props.close();
    }

    onCancel() {
        this.props.close();
    }
}