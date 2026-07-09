/** @odoo-module **/

import {patch} from "@web/core/utils/patch";
import {DiscussApp} from "@mail/core/public_web/discuss_app_model";

patch(DiscussApp.prototype, {
    /**
     * WhatsApp specific filtering for discuss app
     * Only shows WhatsApp gateway channels
     */
    _getWhatsappChannels() {
        if (this.store.discuss.whatsappOnly) {
            return (
                this.store.discuss.channels?.threads?.filter(
                    (channel) => channel.gateway_id?.gateway_type === "whatsapp"
                ) || []
            );
        }
        return this.store.discuss.channels?.threads || [];
    },

    /**
     * Override to filter categories for WhatsApp only view
     */
    _getWhatsappCategories() {
        if (this.store.discuss.whatsappOnly) {
            return (
                this.store.discuss.allCategories?.filter(
                    (cat) => cat.type === "whatsapp" || cat.type === "general"
                ) || []
            );
        }
        return this.store.discuss.allCategories || [];
    },
});
