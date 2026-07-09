import { Thread } from "@mail/core/common/thread";
import { patch } from "@web/core/utils/patch";
import { toRaw } from "@odoo/owl";

patch(Thread.prototype, {
    get orderedMessages() {
        const base = super.orderedMessages;
        const raw = toRaw(base);

        // Only apply gateway filtering for contact and CRM threads
        const relevantModels = ["res.partner", "crm.lead"];
        const isRelevantThread = relevantModels.includes(this.props.thread.model);

        if (!isRelevantThread) {
            return raw;
        }

        // Reactive flag for gateway visibility
        // IMPORTANT: Default to false to ensure WhatsApp messages don't appear in Send Message tab
        const showGatewayMessages = this.props.thread.showGatewayMessages === true;
        
        let filtered;
        if (showGatewayMessages) {
            // Filter only WhatsApp messages (gateway_type === "whatsapp")
            filtered = raw.filter(m => m.gateway_type === "whatsapp");
            
            // For CRM, if no WhatsApp messages found, show placeholder
            if (filtered.length === 0 && this.props.thread.model === "crm.lead") {
                // CRM has no direct WhatsApp messages - they're on the partner
                // The messages should be loaded via _loadCrmPartnerMessages
                console.log("[WhatsApp] No messages found for CRM, partner messages should be loaded separately");
            }
            
            // Sort by date ASCENDING (oldest first) - messages flow from TOP to BOTTOM
            filtered.sort((a, b) => {
                const dateA = a.date ? new Date(a.date) : new Date(0);
                const dateB = b.date ? new Date(b.date) : new Date(0);
                return dateA - dateB; // Ascending order (oldest at top, newest at bottom)
            });
            
            // Keep only last 15 messages (remove oldest if more than 15)
            if (filtered.length > 15) {
                filtered = filtered.slice(-15); // Take last 15 (newest messages)
            }
        } else {
            // Show non-gateway messages (notes, regular messages)
            // This is the DEFAULT behavior - WhatsApp messages should NOT appear here
            filtered = raw.filter(m => !m.gateway_type);
        }

        return filtered;
    }
});
