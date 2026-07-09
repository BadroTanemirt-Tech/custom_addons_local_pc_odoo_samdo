/** @odoo-module **/

import {patch} from "@web/core/utils/patch";
import {registry} from "@web/core/registry";
import {reactive} from "@odoo/owl";
import {user} from "@web/core/user";

/**
 * WhatsApp Discuss Sidebar Service
 * Manages the WhatsApp-only sidebar with only WhatsApp gateway channels
 */
export class WhatsappDiscussSidebarService {
    constructor(env, services) {
        this.busService = services.bus_service;
        this.store = services["mail.store"];
    }

    setup() {
        if (user.settings?.is_whatsapp_sidebar_open !== undefined) {
            this.store.discuss.whatsappSidebar = {
                isOpen: user.settings.is_whatsapp_sidebar_open,
            };
        }
        this.busService.subscribe("res.users.settings", (payload) => {
            if (payload) {
                if (this.store.discuss.whatsappSidebar) {
                    this.store.discuss.whatsappSidebar.isOpen =
                        payload.is_whatsapp_sidebar_open ??
                        this.store.discuss.whatsappSidebar.isOpen;
                }
            }
        });
    }
}

export const whatsappDiscussSidebarService = {
    dependencies: ["bus_service", "mail.store"],
    start(env, services) {
        const sidebar = reactive(
            new WhatsappDiscussSidebarService(env, services)
        );
        sidebar.setup();
        return sidebar;
    },
};

registry
    .category("services")
    .add("mail_gateway_whatsapp.discuss.sidebar", whatsappDiscussSidebarService);
