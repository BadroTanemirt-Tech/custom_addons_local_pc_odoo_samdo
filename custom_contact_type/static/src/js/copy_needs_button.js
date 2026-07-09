/** @odoo-module **/
import { registry } from "@web/core/registry";
import { Component, xml } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class CopyNeedsButton extends Component {
    // Define the template directly inside the class
    static template = xml`
        <button class="btn btn-info ms-2" t-on-click="onClick" type="button">
            <i class="fa fa-copy me-1"/> Copy
        </button>
    `;

    // Accept all props to prevent Odoo from throwing the validation error
    static props = ["*"];

    setup() {
        this.notification = useService("notification");
    }

    async onClick() {
        // Retrieve the computed text from the invisible field we added
        const text = this.props.record.data.customer_needs_text;
        
        if (text) {
            try {
                // Write to clipboard
                await navigator.clipboard.writeText(text);
                this.notification.add("Customer needs successfully copied to clipboard!", { type: "success" });
            } catch (err) {
                console.error("Clipboard Error:", err);
                this.notification.add("Failed to copy to clipboard. Ensure your site uses HTTPS or localhost.", { type: "danger" });
            }
        } else {
            this.notification.add("No content available to copy", { type: "warning" });
        }
    }
}

// Register the widget in Odoo
registry.category("view_widgets").add("copy_needs_button", {
    component: CopyNeedsButton,
});