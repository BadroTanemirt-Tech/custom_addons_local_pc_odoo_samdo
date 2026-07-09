/** @odoo-module **/

import { threadActionsRegistry } from "@mail/core/common/thread_actions";
import { _t } from "@web/core/l10n/translation";

/**
 * Add delete action for WhatsApp gateway channels
 */
threadActionsRegistry.add("delete-whatsapp-channel", {
    condition(component) {
        const thread = component.thread || component.props.thread;
        return (
            thread &&
            thread.channel_type === "gateway" &&
            (thread.gateway?.type === "whatsapp" || 
             thread.gateway_id?.gateway_type === "whatsapp" ||
             (component.env.services.mail?.store?.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp"))
        );
    },
    icon: "fa fa-fw fa-trash",
    name: _t("Delete Contact"),
    async open(component) {
        const thread = component.thread || component.props.thread;
        if (!thread || !thread.id) {
            return;
        }

        const actionService = component.env.services.action;
        const notification = component.env.services.notification;
        const threadId = thread.id;

        try {
            // Open the delete wizard
            await actionService.doAction({
                type: "ir.actions.act_window",
                res_model: "whatsapp.channel.delete",
                views: [[false, "form"]],
                target: "new",
                context: {
                    active_model: "discuss.channel",
                    active_id: threadId,
                },
            });
            
            // Listen for wizard close event
            // After wizard closes, check if thread was deleted and reload if needed
            const checkDeletion = async () => {
                try {
                    const orm = component.env.services.orm;
                    const threadExists = await orm.searchCount(
                        "discuss.channel",
                        [["id", "=", threadId]],
                        { limit: 1 }
                    );
                    
                    if (!threadExists) {
                        // Thread was deleted, show success message and reload
                        notification.add("Channel has been deleted successfully.", {
                            type: "success",
                        });
                        
                        // Reload the WhatsApp discuss app
                        await actionService.doAction({
                            type: "ir.actions.client",
                            tag: "reload",
                        });
                    }
                } catch (error) {
                    console.error("[WhatsApp] Error checking deletion:", error);
                }
            };
            
            // Check after a short delay to allow deletion to complete
            setTimeout(checkDeletion, 1000);
        } catch (error) {
            console.error("[WhatsApp] Error opening delete wizard:", error);
            notification.add("Error opening delete dialog. Please try again.", {
                type: "danger",
            });
        }
    },
    sequence: 200,
    sequenceGroup: 30,
});

