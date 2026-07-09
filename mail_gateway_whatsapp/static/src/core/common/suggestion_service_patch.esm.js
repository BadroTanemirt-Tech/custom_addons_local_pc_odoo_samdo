/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { SuggestionService } from "@mail/core/common/suggestion_service";
import { _t } from "@web/core/l10n/translation";

/**
 * Patch SuggestionService to add slash commands for WhatsApp gateway channels
 */
patch(SuggestionService.prototype, {
    /**
     * Override getSupportedDelimiters to add "/" for WhatsApp gateway channels
     */
    getSupportedDelimiters(thread) {
        // Check if this is a WhatsApp gateway channel
        if (thread && thread.channel_type === "gateway") {
            const isWhatsAppChannel = thread.gateway?.type === "whatsapp" ||
                                     (thread.gateway_id &&
                                      this.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp");
            if (isWhatsAppChannel) {
                // Add "/" for commands, keep # for channels and : for canned responses
                return [["/"], ["#"], [":"]];
            }
        }
        // For non-WhatsApp channels, use original behavior
        return super.getSupportedDelimiters(...arguments);
    },
    
    /**
     * Override searchSuggestions to handle "/" commands for WhatsApp
     */
    searchSuggestions({ delimiter, term }, { thread, sort = false } = {}) {
        // Handle "/" commands for WhatsApp gateway channels
        if (delimiter === "/" && thread && thread.channel_type === "gateway") {
            const isWhatsAppChannel = thread.gateway?.type === "whatsapp" ||
                                     (thread.gateway_id &&
                                      this.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp");
            if (isWhatsAppChannel) {
                return this.searchWhatsAppCommands(term, thread);
            }
        }
        return super.searchSuggestions(...arguments);
    },
    
    /**
     * Search WhatsApp slash commands
     */
    searchWhatsAppCommands(term, thread) {
        const commands = [
            {
                id: "contact",
                name: "contact",
                description: _t("Open Contact form"),
                icon: "fa-user",
            },
            {
                id: "lead",
                name: "lead",
                description: _t("Open or create CRM opportunity"),
                icon: "fa-briefcase",
            },
        ];
        
        // Filter commands based on search term
        let filtered = commands;
        if (term) {
            const lowerTerm = term.toLowerCase();
            filtered = commands.filter(cmd => 
                cmd.name.toLowerCase().includes(lowerTerm) ||
                cmd.description.toLowerCase().includes(lowerTerm)
            );
        }
        
        return {
            suggestions: filtered.map(cmd => ({
                id: cmd.id,
                name: cmd.name,
                label: cmd.name, // label is used by suggestion.insert
                description: cmd.description,
                icon: cmd.icon,
                isCommand: true,
            })),
            type: "Command",
        };
    },
});

