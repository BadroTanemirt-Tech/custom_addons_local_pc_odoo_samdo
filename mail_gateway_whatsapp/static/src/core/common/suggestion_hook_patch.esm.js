/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { UseSuggestion } from "@mail/core/common/suggestion_hook";

/**
 * Patch UseSuggestion to add "/" commands support for WhatsApp gateway channels
 */
patch(UseSuggestion.prototype, {
    /**
     * Override detect to enable "/" commands for WhatsApp gateway channels
     */
    detect() {
        const result = super.detect();
        
        // Check if this is a WhatsApp gateway channel
        const thread = this.thread;
        if (thread && thread.channel_type === "gateway") {
            const isWhatsAppChannel = thread.gateway?.type === "whatsapp" ||
                                     (thread.gateway_id &&
                                      this.composer.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp");
            if (isWhatsAppChannel) {
                // Clear search if delimiter is "@" (not supported for WhatsApp)
                if (this.search.delimiter === "@") {
                    this.clearSearch();
                }
                // "/" commands are already detected by base class
            }
        }
        
        return result;
    },
    
    /**
     * Override insert to handle command insertion
     */
    insert(option) {
        // For command options, insert the command name directly
        if (option.isCommand) {
            const position = this.composer.selection.start;
            const text = this.composer.text;
            let before = text.substring(0, this.search.position + 1); // Include "/"
            let after = text.substring(position, text.length);
            
            this.clearSearch();
            // Insert command name (without space after, user can add it)
            this.composer.text = before + option.label + after;
            this.composer.selection.start = before.length + option.label.length;
            this.composer.selection.end = before.length + option.label.length;
            this.composer.forceCursorMove = true;
            return;
        }
        
        // For other options, use default behavior
        return super.insert(...arguments);
    },
});

