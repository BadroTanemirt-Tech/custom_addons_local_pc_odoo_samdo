/** @odoo-module **/

import { threadActionsRegistry } from "@mail/core/common/thread_actions";
import { _t } from "@web/core/l10n/translation";

/**
 * Patch expand-discuss action to use WhatsApp Discuss for WhatsApp gateway channels
 * We need to patch the registry getter to return a modified action
 */
const originalAction = threadActionsRegistry.get("expand-discuss");
if (originalAction) {
    // Store original functions
    const originalName = originalAction.name;
    const originalOpen = originalAction.open;
    
    // Patch the name function
    // Always replace name with a function that checks for WhatsApp channels
    originalAction.name = function(component) {
        // Check if this is a WhatsApp gateway channel
        const thread = component.thread;
        if (thread && thread.channel_type === "gateway") {
            const isWhatsAppChannel = thread.gateway?.type === "whatsapp" ||
                                     (thread.gateway_id && 
                                      component.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp");
            if (isWhatsAppChannel) {
                return _t("Open in WhatsApp");
            }
        }
        // Use original name if not WhatsApp channel
        if (originalName && typeof originalName === "function") {
            return originalName.call(this, component);
        } else if (typeof originalName === "string") {
            return _t(originalName);
        }
        return _t("Open in Discuss");
    };
    
    // Patch the open function
    if (originalOpen) {
        originalAction.open = function(component) {
            const thread = component.thread;
            // Check if this is a WhatsApp gateway channel
            if (thread && thread.channel_type === "gateway") {
                const isWhatsAppChannel = thread.gateway?.type === "whatsapp" ||
                                         (thread.gateway_id && 
                                          component.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp");
                if (isWhatsAppChannel) {
                    // Use WhatsApp Discuss action instead of regular Discuss
                    component.actionService.doAction(
                        {
                            type: "ir.actions.client",
                            tag: "mail_gateway_whatsapp.discuss",
                        },
                        {
                            clearBreadcrumbs: this.shouldClearBreadcrumbs ? this.shouldClearBreadcrumbs(component) : false,
                            additionalContext: { active_id: `discuss.channel_${thread.id}` },
                        }
                    );
                    return;
                }
            }
            // For non-WhatsApp channels, use original behavior
            return originalOpen.call(this, component);
        };
    }
}

