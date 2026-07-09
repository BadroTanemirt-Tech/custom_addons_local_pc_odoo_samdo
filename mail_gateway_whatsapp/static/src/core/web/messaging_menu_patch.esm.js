/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { MessagingMenu } from "@mail/core/public_web/messaging_menu";

patch(MessagingMenu.prototype, {
    /**
     * Override openDiscussion to open chat window for WhatsApp gateway channels
     * This is called when clicking on notifications in messaging menu
     */
    openDiscussion(thread) {
        if (!thread) {
            return super.openDiscussion(...arguments);
        }
        
        // Check if this is a gateway channel
        const isGatewayChannel = thread.channel_type === "gateway";
        
        if (isGatewayChannel) {
            // Check if this is a WhatsApp gateway channel
            let isWhatsAppGateway = false;
            
            // Method 1: Check gateway type directly
            if (thread.gateway?.type === "whatsapp") {
                isWhatsAppGateway = true;
            }
            // Method 2: Check gateway_id and get gateway from store
            else if (thread.gateway_id) {
                const gateway = this.store.Gateway?.records?.[thread.gateway_id];
                if (gateway?.type === "whatsapp" || gateway?.gateway_type === "whatsapp") {
                    isWhatsAppGateway = true;
                }
            }
            // Method 3: Check if thread is in WhatsApp gateway threads list
            if (!isWhatsAppGateway && this.store.discuss?.gateway?.threads?.length > 0) {
                const gatewayThread = this.store.discuss.gateway.threads.find(t => t.id === thread.id);
                if (gatewayThread) {
                    if (gatewayThread.gateway?.type === "whatsapp") {
                        isWhatsAppGateway = true;
                    } else if (gatewayThread.gateway_id) {
                        const gateway = this.store.Gateway?.records?.[gatewayThread.gateway_id];
                        if (gateway?.type === "whatsapp" || gateway?.gateway_type === "whatsapp") {
                            isWhatsAppGateway = true;
                        }
                    }
                }
            }
            
            if (isWhatsAppGateway) {
                // For WhatsApp gateway channels, always open chat window
                // This ensures chat window appears when clicking from notifications
                // Clear whatsappOnly flag if set
                if (this.store.discuss?.whatsappOnly) {
                    this.store.discuss.whatsappOnly = false;
                }
                
                // Force open chat window directly
                let chatWindow = this.store.ChatWindow.get({ thread });
                if (!chatWindow) {
                    chatWindow = this.store.ChatWindow.insert({ thread, fromMessagingMenu: true });
                }
                
                // Ensure chat window is in opened list (move to front if already there)
                this.store.chatHub.opened.delete(chatWindow);
                this.store.chatHub.opened.unshift(chatWindow);
                
                // Open chat window if not already open
                if (!chatWindow.isOpen) {
                    chatWindow.open();
                }
                
                // Focus chat window if not mobile
                if (!this.store.env.services.ui.isSmall && chatWindow.focus) {
                    chatWindow.focus();
                } else if (this.store.env.services.ui.isSmall) {
                    thread.markAsRead();
                }
                
                // Notify chat window state change
                if (chatWindow.notifyState) {
                    chatWindow.notifyState();
                }
                
                this.dropdown.close();
                return;
            }
        }
        
        // For other threads, use default behavior
        return super.openDiscussion(...arguments);
    },
    
    /**
     * Override openThread to open chat window for WhatsApp gateway channels
     * instead of form view, even when discuss is active
     */
    openThread(thread) {
        if (!thread) {
            return super.openThread(...arguments);
        }
        
        // Check if this is a gateway channel
        const isGatewayChannel = thread.channel_type === "gateway";
        
        if (isGatewayChannel) {
            // Check if this is a WhatsApp gateway channel
            // Try multiple ways to detect WhatsApp gateway
            let isWhatsAppGateway = false;
            
            // Method 1: Check gateway type directly
            if (thread.gateway?.type === "whatsapp") {
                isWhatsAppGateway = true;
            }
            // Method 2: Check gateway_id and get gateway from store
            else if (thread.gateway_id) {
                // Try to get gateway from store
                const gateway = this.store.Gateway?.records?.[thread.gateway_id];
                if (gateway?.type === "whatsapp" || gateway?.gateway_type === "whatsapp") {
                    isWhatsAppGateway = true;
                }
            }
            // Method 3: Check if thread is in WhatsApp gateway threads list
            if (!isWhatsAppGateway && this.store.discuss?.gateway?.threads?.length > 0) {
                const gatewayThread = this.store.discuss.gateway.threads.find(t => t.id === thread.id);
                if (gatewayThread) {
                    if (gatewayThread.gateway?.type === "whatsapp") {
                        isWhatsAppGateway = true;
                    } else if (gatewayThread.gateway_id) {
                        const gateway = this.store.Gateway?.records?.[gatewayThread.gateway_id];
                        if (gateway?.type === "whatsapp" || gateway?.gateway_type === "whatsapp") {
                            isWhatsAppGateway = true;
                        }
                    }
                }
            }
            
            if (isWhatsAppGateway) {
                // For WhatsApp gateway channels, always open chat window
                // This ensures chat window appears when clicking from notifications
                // Clear whatsappOnly flag if set (in case user exited WhatsApp but flag wasn't cleared)
                if (this.store.discuss?.whatsappOnly) {
                    this.store.discuss.whatsappOnly = false;
                }
                
                // Force open chat window directly - bypass all discuss.isActive checks
                // Get or create chat window
                let chatWindow = this.store.ChatWindow.get({ thread });
                if (!chatWindow) {
                    chatWindow = this.store.ChatWindow.insert({ thread, fromMessagingMenu: true });
                }
                
                // Ensure chat window is in opened list (move to front if already there)
                this.store.chatHub.opened.delete(chatWindow);
                this.store.chatHub.opened.unshift(chatWindow);
                
                // Open chat window if not already open
                if (!chatWindow.isOpen) {
                    chatWindow.open();
                }
                
                // Focus chat window if not mobile
                if (!this.store.env.services.ui.isSmall && chatWindow.focus) {
                    chatWindow.focus();
                } else if (this.store.env.services.ui.isSmall) {
                    // On mobile, mark thread as read
                    thread.markAsRead();
                }
                
                // Notify chat window state change
                if (chatWindow.notifyState) {
                    chatWindow.notifyState();
                }
                
                this.dropdown.close();
                return;
            }
        }
        
        // For other threads, use default behavior
        return super.openThread(...arguments);
    },
});

