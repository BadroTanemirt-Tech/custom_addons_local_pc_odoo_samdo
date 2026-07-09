/** @odoo-module **/

/**
 * Main entry point for WhatsApp Discuss App
 * This file ensures all modules are properly loaded and registered
 */

// Import all WhatsApp modules
import "./whatsapp_discuss_app.esm";
import "./whatsapp_discuss_client_action.esm";
import "./whatsapp_discuss_app_model_patch.esm";
import "./discuss_gateway_category_patch.esm";
import "./whatsapp_discuss_sidebar_service.esm";
import "./thread_model_whatsapp_patch.esm";
import "./messaging_menu_patch.esm";
import "./chat_hub_patch.esm";
import "./channel_member_list_patch.esm";
import "./discuss_client_action_patch.esm";
import "./whatsapp_thread_actions.esm";
import "../../discuss/core/web/thread_actions_patch.esm";
import "../../views/partner_form_patch.esm";
import "../common/suggestion_hook_patch.esm";
import "../common/suggestion_service_patch.esm";
import "./hard_reload_client_action.esm";
import "../../components/chat_window/chat_window_patch.esm";

// All modules are now loaded and registered
console.log("[WhatsApp Discuss] All modules loaded successfully");
