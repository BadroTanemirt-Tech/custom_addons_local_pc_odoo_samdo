/** @odoo-module **/

import { registry } from "@web/core/registry";
import { WhatsappDiscussApp } from "./whatsapp_discuss_app.esm";

/**
 * WhatsApp Discuss Client Action Handler
 * Registered with tag 'mail_gateway_whatsapp.discuss'
 * Opens the WhatsApp-only discuss interface when user clicks the app/menu
 */

// Register action handler
registry.category("actions").add("mail_gateway_whatsapp.discuss", WhatsappDiscussApp);
