/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { Composer } from "@mail/core/common/composer";

/**
 * Patch Composer to support WhatsApp command suggestions
 */
patch(Composer.prototype, {
    get navigableListProps() {
        const props = super.navigableListProps;
        
        // Check if we have command suggestions
        if (this.suggestion?.state?.items?.type === "Command") {
            const suggestions = this.suggestion.state.items.suggestions;
            return {
                ...props,
                optionTemplate: "mail_gateway_whatsapp.Composer.suggestionCommand",
                options: suggestions.map((suggestion) => ({
                    label: suggestion.name,
                    help: suggestion.description,
                    icon: suggestion.icon,
                    classList: "o-mail-Composer-suggestion",
                })),
            };
        }
        
        return props;
    },
});

