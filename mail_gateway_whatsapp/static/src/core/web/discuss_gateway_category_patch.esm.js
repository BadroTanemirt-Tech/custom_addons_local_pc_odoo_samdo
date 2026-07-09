/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { DiscussAppCategory } from "@mail/core/public_web/discuss_app_category_model";

patch(DiscussAppCategory.prototype, {
    get isVisible() {
        if (this.id === "gateway") {
            return this.store.discuss.whatsappOnly === true;
        }
        if (this.store.discuss.whatsappOnly) {
             return false; 
        }
        return super.isVisible;
    },
});