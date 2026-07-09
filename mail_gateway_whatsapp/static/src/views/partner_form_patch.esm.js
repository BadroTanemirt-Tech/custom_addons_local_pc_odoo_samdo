/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { FormController } from "@web/views/form/form_controller";
import { browser } from "@web/core/browser/browser";
import { useService } from "@web/core/utils/hooks";
import { useEffect, onMounted } from "@odoo/owl";

patch(FormController.prototype, {
    setup() {
        super.setup(...arguments);
        this.actionService = useService("action");
        
        // Check if we should do hard reload after opening partner form (from WhatsApp)
        // This should be done on mount, not on save
        onMounted(() => {
            const context = this.props?.context || this.env?.services?.action?.currentController?.context || {};
            const shouldHardReload = context?.hard_reload_after_open;
            
            if (shouldHardReload && this.props?.resModel === "res.partner" && this.props?.resId) {
                // Wait a bit for the form to render, then do hard reload
                // This will refresh the page and keep the partner form open
                setTimeout(() => {
                    // Get current URL and add cache-busting parameter for hard reload
                    const timestamp = new Date().getTime();
                    const currentUrl = browser.location.href;
                    const separator = currentUrl.includes("?") ? "&" : "?";
                    const hash = browser.location.hash || "";
                    const urlWithoutHash = currentUrl.split("#")[0];
                    const cacheBustUrl = `${urlWithoutHash}${separator}_nocache=${timestamp}${hash}`;
                    
                    // Do hard reload (like Ctrl + Shift + R) which will keep the current page (partner form)
                    browser.location.replace(cacheBustUrl);
                }, 300);
            }
        });
    },

    /**
     * Override onRecordSaved to handle refresh WhatsApp after save
     */
    async onRecordSaved(record, changes) {
        const result = await super.onRecordSaved(...arguments);

        // Check if we should refresh WhatsApp after save
        const context = this.props?.context || this.env?.services?.action?.currentController?.context || {};
        const shouldRefresh = context?.refresh_whatsapp_after_save;
        
        if (shouldRefresh && record.resModel === "res.partner" && record.resId) {
            // Wait a bit for the server to process the partner creation
            setTimeout(() => {
                // Check if we're currently on WhatsApp page
                const currentPath = browser.location.pathname;
                if (currentPath.includes('/discuss-whatsapp')) {
                    // Reload the WhatsApp page to refresh contacts
                    browser.location.reload();
                } else {
                    // If not on WhatsApp page, try to navigate to WhatsApp
                    if (this.actionService) {
                        this.actionService.doAction({
                            type: "ir.actions.client",
                            tag: "mail_gateway_whatsapp.discuss",
                        });
                    }
                }
            }, 500);
        }

        return result;
    },
});

