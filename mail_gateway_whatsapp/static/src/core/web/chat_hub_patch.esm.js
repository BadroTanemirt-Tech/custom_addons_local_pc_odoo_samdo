/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ChatHub } from "@mail/core/common/chat_hub";

patch(ChatHub.prototype, {
    /**
     * Override isShown to show ChatHub for WhatsApp gateway channels
     * Even when discuss.isActive is true, we want to show WhatsApp chat windows
     */
    get isShown() {
        // If we're in WhatsApp-only mode, always show ChatHub
        if (this.store.discuss?.whatsappOnly) {
            return true;
        }
        
        // Helper function to check if a chat window is WhatsApp gateway
        const isWhatsAppChatWindow = (cw) => {
            const thread = cw.thread;
            if (!thread || thread.channel_type !== "gateway") {
                return false;
            }
            // Check if it's a WhatsApp gateway channel
            return (
                thread.gateway?.type === "whatsapp" ||
                (thread.gateway_id && 
                 this.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp") ||
                (thread.gateway_id && 
                 this.store.Gateway?.records?.[thread.gateway_id]?.gateway_type === "whatsapp")
            );
        };
        
        // Check if there are any WhatsApp gateway chat windows open (opened or folded)
        // If yes, show ChatHub even when discuss.isActive is true
        const hasWhatsAppChatWindows = this.chatHub.opened.some(isWhatsAppChatWindow) ||
                                       this.chatHub.folded.some(isWhatsAppChatWindow);
        
        // If there are WhatsApp chat windows (opened or folded), always show ChatHub
        if (hasWhatsAppChatWindows) {
            return true;
        }
        
        // Otherwise, use default behavior (hide when discuss.isActive)
        return super.isShown && !this.store.discuss.isActive;
    },
});

