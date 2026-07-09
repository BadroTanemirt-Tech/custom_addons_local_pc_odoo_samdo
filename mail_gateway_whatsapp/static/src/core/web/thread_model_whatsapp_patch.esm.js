/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { Thread } from "@mail/core/common/thread_model";
import { browser } from "@web/core/browser/browser";

/**
 * Patch Thread model to separate WhatsApp Discuss from regular Discuss
 * When in WhatsApp mode, thread selections should not affect regular Discuss
 * and URL routing should use WhatsApp path
 */
patch(Thread.prototype, {
    /**
     * Override setAsDiscussThread to prevent cross-contamination between
     * WhatsApp and regular Discuss
     * @param {boolean} pushState
     */
    setAsDiscussThread(pushState) {
        // Check if we're in WhatsApp mode
        const isWhatsAppMode = this.store.discuss?.whatsappOnly === true;
        
        // Only proceed if this is a WhatsApp channel and we're in WhatsApp mode,
        // OR if this is not a WhatsApp channel and we're NOT in WhatsApp mode
        const isWhatsAppChannel = this.gateway?.type === "whatsapp" || 
                                   this.gateway_id?.gateway_type === "whatsapp" ||
                                   (this.store.discuss?.gateway?.threads?.includes && 
                                    this.store.discuss.gateway.threads.includes(this));
        
        // Prevent selecting non-WhatsApp channels in WhatsApp mode
        if (isWhatsAppMode && !isWhatsAppChannel) {
            // Don't set thread if we're in WhatsApp mode and trying to select non-WhatsApp channel
            return;
        }
        
        // Prevent selecting WhatsApp channels in regular Discuss mode
        if (!isWhatsAppMode && isWhatsAppChannel) {
            // Don't set thread if we're in regular Discuss and trying to select WhatsApp channel
            return;
        }
        
        // Call original implementation
        const result = super.setAsDiscussThread(...arguments);
        
        return result;
    },

    /**
     * Override setActiveURL to use WhatsApp path when in WhatsApp mode
     */
    setActiveURL() {
        const isWhatsAppMode = this.store.discuss.whatsappOnly === true;
        
        if (isWhatsAppMode) {
            // Use WhatsApp-specific URL path
            const channelId = typeof this.id === "string" 
                ? this.id.split("_")[1] 
                : this.id;
            
            browser.history.pushState(
                browser.history.state,
                null,
                `/discuss-whatsapp${channelId ? `/channel/${channelId}` : ''}${browser.location.search}`
            );
        } else {
            // Use regular Discuss path
            super.setActiveURL(...arguments);
        }
    },
});

