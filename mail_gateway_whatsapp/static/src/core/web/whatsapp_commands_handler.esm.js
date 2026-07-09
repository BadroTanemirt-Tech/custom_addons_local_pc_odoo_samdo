/** @odoo-module **/

import { registry } from "@web/core/registry";

/**
 * Service to handle WhatsApp commands (/contacts, /contact, /crm, /lead) via bus notifications
 */
export const whatsappCommandsService = {
    dependencies: ["bus_service", "action", "notification"],
    
    start(env, { bus_service, action, notification }) {
        // Subscribe to bus notifications for WhatsApp navigation commands
        bus_service.subscribe("mail_gateway_whatsapp/navigate", (payload) => {
            _handleNavigate(action, payload);
        });
        
        bus_service.subscribe("mail_gateway_whatsapp/open_partner", (payload) => {
            _handleOpenPartner(action, payload);
        });
        
        bus_service.subscribe("mail_gateway_whatsapp/open_crm", (payload) => {
            _handleOpenCrm(action, payload);
        });
        
        // Handle notifications (warnings, info, etc.)
        bus_service.subscribe("mail_gateway_whatsapp/notification", (payload) => {
            _handleNotification(notification, payload);
        });
        
        // Handle wizard opening
        bus_service.subscribe("mail_gateway_whatsapp/open_wizard", (payload) => {
            _handleOpenWizard(action, notification, payload);
        });
        
        return {};
    },
};

function _handleNavigate(action, payload) {
    if (!payload) {
        return;
    }
    
    // Handle URL-based navigation with hard refresh
    if (payload.url && payload.hard_refresh) {
        // Fix: Replace localhost URL with current page's origin
        // This handles cases where web.base.url is set to localhost but the user
        // is accessing Odoo from a different URL (e.g., test-odoo.samdo.ae)
        let targetUrl = payload.url;
        const currentOrigin = window.location.origin;
        
        // Check if the URL is from localhost but we're not on localhost
        if (targetUrl.includes('localhost') && !currentOrigin.includes('localhost')) {
            // Extract the path portion of the URL (after the origin)
            try {
                const urlObj = new URL(targetUrl);
                // Replace the origin with current page's origin
                targetUrl = currentOrigin + urlObj.pathname + urlObj.hash + urlObj.search;
            } catch (e) {
                // If URL parsing fails, try simple string replacement
                targetUrl = targetUrl.replace(/https?:\/\/localhost(:\d+)?/, currentOrigin);
            }
        }
        
        // Navigate to URL with hard refresh
        window.location.href = targetUrl;
        return;
    }
    
    // Fallback: Execute the action directly
    if (payload.action) {
        action.doAction(payload.action);
    }
}

function _handleOpenPartner(action, payload) {
    if (!payload) {
        return;
    }
    
    // If action is provided, use it directly
    if (payload.action) {
        action.doAction(payload.action);
        return;
    }
    
    // Otherwise, use partner_id
    if (payload.partner_id) {
        action.doAction({
            type: "ir.actions.act_window",
            res_model: "res.partner",
            res_id: payload.partner_id,
            views: [[false, "form"]],
            target: "current",
        });
    }
}

function _handleOpenCrm(action, payload) {
    if (!payload) {
        return;
    }
    
    // If action is provided, use it directly
    if (payload.action) {
        action.doAction(payload.action);
        return;
    }
    
    // Otherwise, use partner_id to open wizard
    if (payload.partner_id) {
        action.doAction({
            type: "ir.actions.act_window",
            res_model: "whatsapp.navigation.wizard",
            context: {
                default_partner_id: payload.partner_id,
                default_action_type: "crm",
            },
            views: [[false, "form"]],
            target: "new",
        });
    }
}

function _handleNotification(notification, payload) {
    if (!payload) {
        return;
    }
    
    // Map notification types to Odoo notification service types
    const typeMap = {
        "info": "info",
        "success": "success",
        "warning": "warning",
        "danger": "danger",
    };
    
    const notificationType = typeMap[payload.type] || "info";
    
    notification.add(payload.message, {
        title: payload.title,
        type: notificationType,
        sticky: payload.sticky || false,
    });
}

function _handleOpenWizard(action, notification, payload) {
    if (!payload) {
        return;
    }
    
    // Show informational message if provided
    if (payload.message) {
        notification.add(payload.message, {
            title: "Information",
            type: "info",
            sticky: false,
        });
    }
    
    // If action is provided, use it directly
    if (payload.action) {
        action.doAction(payload.action);
        return;
    }
    
    // Otherwise, open the navigation wizard with partner_id
    if (payload.partner_id) {
        action.doAction({
            type: "ir.actions.act_window",
            res_model: "whatsapp.navigation.wizard",
            context: {
                default_partner_id: payload.partner_id,
            },
            views: [[false, "form"]],
            target: "new",
        });
    }
}

// Register the service
registry.category("services").add("whatsapp_commands", whatsappCommandsService);

