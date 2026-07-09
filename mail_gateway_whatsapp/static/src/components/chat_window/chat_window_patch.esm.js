/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ChatWindow } from "@mail/core/common/chat_window";

/**
 * Patch ChatWindow to set composerType="gateway" for WhatsApp gateway channels
 * This ensures the composer uses the gateway composer instead of the regular one
 */
patch(ChatWindow.prototype, {
    /**
     * Override composerType to return "gateway" for WhatsApp gateway channels
     */
    get composerType() {
        // First check default behavior (for non-channel threads)
        if (this.thread && this.thread.model !== "discuss.channel") {
            return "note";
        }
        
        // Check if this is a gateway channel
        if (this.thread && this.thread.channel_type === "gateway") {
            // Check if it's a WhatsApp gateway channel
            // Method 1: Check gateway object directly
            let isWhatsAppGateway = false;
            if (this.thread.gateway?.type === "whatsapp") {
                isWhatsAppGateway = true;
            }
            // Method 2: Check gateway_id and get gateway from store
            else if (this.thread.gateway_id) {
                const gateway = this.store.Gateway?.records?.[this.thread.gateway_id];
                if (gateway?.type === "whatsapp" || gateway?.gateway_type === "whatsapp") {
                    isWhatsAppGateway = true;
                }
            }
            // Method 3: Check gateway_name (fallback)
            else if (this.thread.gateway_name && 
                     (this.thread.gateway_name.toLowerCase().includes("whatsapp") ||
                      this.thread.gateway_name.toLowerCase().includes("whats"))) {
                isWhatsAppGateway = true;
            }
            
            if (isWhatsAppGateway) {
                return "gateway";
            }
        }
        
        // Default behavior
        return undefined;
    },
});

