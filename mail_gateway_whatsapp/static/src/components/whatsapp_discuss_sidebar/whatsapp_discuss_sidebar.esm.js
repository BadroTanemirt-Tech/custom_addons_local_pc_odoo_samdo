/** @odoo-module **/

import {Component, useState, useEffect} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";

export class WhatsappDiscussSidebar extends Component {
    static template = "mail_gateway_whatsapp.whatsapp_discuss_sidebar";
    static props = {};

    setup() {
        this.store = useState(useService("mail.store"));
    }

    /**
     * Get only WhatsApp gateway channels
     */
    _getWhatsappChannels() {
        const threads = this.store.discuss.gateway?.threads || [];
        
        return threads.filter((channel) => {
            return (
                channel.gateway_id &&
                channel.gateway_id.gateway_type === "whatsapp"
            );
        });
    }

    selectChannel(channel) {
        this.store.discuss.thread = channel;
    }

    selectCategory(category) {
        // no-op: category selection handled by main discuss app
    }
}

registry
    .category("components")
    .add(
        "mail_gateway_whatsapp.WhatsappDiscussSidebar",
        WhatsappDiscussSidebar
    );
