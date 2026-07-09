/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { DiscussClientAction } from "@mail/core/public_web/discuss_client_action";

patch(DiscussClientAction.prototype, {
    /**
     * Override restoreDiscussThread to clear WhatsApp gateway threads
     * when entering regular Discuss mode
     */
    async restoreDiscussThread(props) {
        // Check if current thread is a WhatsApp gateway channel
        // If yes, clear it before restoring (to prevent WhatsApp threads from showing in Discuss)
        if (this.store.discuss?.thread) {
            const currentThread = this.store.discuss.thread;
            const isWhatsAppChannel = currentThread.channel_type === "gateway" &&
                                     (currentThread.gateway?.type === "whatsapp" ||
                                      (currentThread.gateway_id && 
                                       this.store.Gateway?.records?.[currentThread.gateway_id]?.type === "whatsapp"));
            
            // If current thread is WhatsApp gateway channel, clear it
            // This prevents WhatsApp threads from showing in regular Discuss
            if (isWhatsAppChannel && !this.store.discuss?.whatsappOnly) {
                this.store.discuss.thread = undefined;
            }
        }
        
        // Call original implementation
        return await super.restoreDiscussThread(...arguments);
    },
});

