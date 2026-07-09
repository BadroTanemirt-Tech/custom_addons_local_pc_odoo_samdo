import { Chatter } from "@mail/chatter/web_portal/chatter";
import { GatewayFollower } from "../gateway_follower/gateway_follower.esm";
import { patch } from "@web/core/utils/patch";
import { useService } from "@web/core/utils/hooks";
import { onWillUnmount } from "@odoo/owl";

// Add GatewayFollower component only if it exists
patch(Chatter, {
    components: { ...Chatter.components, GatewayFollower },
});

patch(Chatter.prototype, {
    setup() {
        super.setup(...arguments);
        this.orm = useService("orm");
        this.action = useService("action");
        this.notification = useService("notification");
        this.store = useService("mail.store");
        this.busService = useService("bus_service");
        
        // Subscribe to multiple bus events to refresh messages when new WhatsApp messages arrive
        this.busService.subscribe("mail.record/insert", (payload) => {
            this._onBusNotification(payload);
        });
        
        // Also subscribe to discuss.channel/new_message for channel updates
        this.busService.subscribe("discuss.channel/new_message", (payload) => {
            this._onChannelNewMessage(payload);
        });
        
        // Start periodic refresh when showing gateway messages
        this._gatewayRefreshInterval = null;
        
        // Cleanup on unmount
        onWillUnmount(() => {
            if (this._gatewayRefreshInterval) {
                clearInterval(this._gatewayRefreshInterval);
                this._gatewayRefreshInterval = null;
            }
        });
    },
    
    /**
     * Override _onMounted to reset showGatewayMessages when chatter is mounted
     * This ensures WhatsApp messages don't appear in Send Message when navigating from WhatsApp
     */
    _onMounted() {
        // ALWAYS reset showGatewayMessages when chatter is mounted
        // This prevents WhatsApp messages from showing in Send Message tab
        if (this.state.thread) {
            this.state.thread.showGatewayMessages = false;
        }
        // Reset composer type to default (not gateway)
        this.state.composerType = false;
        // Stop any gateway refresh
        this._stopGatewayRefresh();
        
        // Call super
        super._onMounted();
    },
    
    /**
     * Override load to reset showGatewayMessages when thread changes
     */
    load(thread, requestList) {
        // Check if we're loading a different thread
        const isNewThread = !this._lastThreadId || (thread && this._lastThreadId !== thread.id);
        
        // Reset showGatewayMessages when:
        // 1. Loading a new/different thread
        // 2. OR not explicitly in gateway mode
        if (thread) {
            if (isNewThread || this.state.composerType !== "gateway") {
                thread.showGatewayMessages = false;
                // Also reset composer type for new threads
                if (isNewThread) {
                    this.state.composerType = false;
                }
            }
            // Track the current thread ID
            this._lastThreadId = thread.id;
        }
        return super.load(thread, requestList);
    },
    
    /**
     * Handle bus notification for mail.record/insert
     */
    _onBusNotification(payload) {
        if (!this.state.thread || !payload) return;
        
        const thread = this.state.thread;
        if (thread.showGatewayMessages === true) {
            // Check if notification is for our thread
            if (payload["mail.message"]) {
                // Refresh messages
                this.load(thread, ["messages"]);
            }
        }
    },
    
    /**
     * Handle bus notification for new channel messages
     * This is triggered when a message is posted to a discuss.channel
     */
    async _onChannelNewMessage(payload) {
        if (!this.state.thread || !payload) return;
        
        const thread = this.state.thread;
        // Only refresh if we're showing gateway messages for a partner or CRM
        if (thread.showGatewayMessages === true && (thread.model === "res.partner" || thread.model === "crm.lead")) {
            // Refresh messages after a short delay to allow the message to be copied
            // Use a longer delay to prevent rapid re-rendering that could cause letter-by-letter display
            setTimeout(() => {
                this.load(thread, ["messages"]);
            }, 1000);
        }
    },
    
    /**
     * Start periodic refresh for gateway messages
     */
    _startGatewayRefresh() {
        if (this._gatewayRefreshInterval) return;
        
        // Refresh every 10 seconds when showing gateway messages (increased from 5 to reduce re-rendering)
        // This prevents rapid re-rendering that could cause letter-by-letter display issues
        this._gatewayRefreshInterval = setInterval(() => {
            if (this.state.thread && this.state.thread.showGatewayMessages === true) {
                // Use requestAnimationFrame to batch DOM updates and prevent letter-by-letter rendering
                requestAnimationFrame(() => {
                    this.load(this.state.thread, ["messages"]);
                });
            }
        }, 10000);
    },
    
    /**
     * Stop periodic refresh
     */
    _stopGatewayRefresh() {
        if (this._gatewayRefreshInterval) {
            clearInterval(this._gatewayRefreshInterval);
            this._gatewayRefreshInterval = null;
        }
    },
    
    /**
     * Override onPostCallback to maintain gateway composer state after sending
     */
    onPostCallback() {
        // Save current composer type BEFORE calling super
        const wasGateway = this.state.composerType === "gateway";
        const thread = this.state.thread;
        
        // Call super to handle the post callback
        super.onPostCallback();
        
        // If we were in gateway mode, restore it after the callback
        if (wasGateway && thread) {
            // Keep the composer in gateway mode
            this.state.composerType = "gateway";
            // Keep showing gateway messages
            thread.showGatewayMessages = true;
            // Reload messages to show the new message
            this.load(thread, ["messages"]);
        }
    },
    
    async toggleComposer(mode = false) {
        const thread = this.state.thread;
        if (!thread) return;

        // ALWAYS reset showGatewayMessages before calling super
        // This ensures proper state when switching between tabs
        thread.showGatewayMessages = false;
        this._stopGatewayRefresh();

        // Call super first to update composerType
        super.toggleComposer(mode);
        
        // After super call, set showGatewayMessages ONLY if composerType is "gateway"
        // This ensures WhatsApp messages only appear in WhatsApp tab
        if (this.state.composerType === "gateway") {
            thread.showGatewayMessages = true;
            
            // For CRM, load WhatsApp messages from linked partner
            if (thread.model === "crm.lead") {
                await this._loadCrmPartnerMessages(thread);
            }
            
            // Start periodic refresh for real-time updates
            this._startGatewayRefresh();
        } else {
            // Explicitly set to false for all other composer types
            thread.showGatewayMessages = false;
            this._stopGatewayRefresh();
        }
    },
    
    /**
     * For CRM, load WhatsApp messages from the linked partner
     */
    async _loadCrmPartnerMessages(thread) {
        if (!thread || thread.model !== "crm.lead") {
            return;
        }
        
        try {
            // Get partner_id from the CRM opportunity
            const opportunity = await this.orm.read("crm.lead", [thread.id], ["partner_id"]);
            if (!opportunity || !opportunity[0] || !opportunity[0].partner_id) {
                this.notification.add("No contact linked to this opportunity. Please link a contact first.", {
                    type: "warning",
                });
                return;
            }
            
            const partnerId = opportunity[0].partner_id[0];
            
            // Store the linked partner ID on the thread for message filtering
            thread.linkedPartnerId = partnerId;
            
            // Load messages and trigger refresh
            this.load(thread, ["messages"]);
            
        } catch (error) {
            console.error("[Chatter] Error loading CRM partner messages:", error);
        }
    },
    
    /**
     * Open WhatsApp chat for the current partner or CRM opportunity (with hard refresh)
     */
    async openWhatsAppChat() {
        const thread = this.state.thread;
        if (!thread || (thread.model !== "res.partner" && thread.model !== "crm.lead")) {
            return;
        }
        
        let partnerId = null;
        
        // Get partner_id from thread
        if (thread.model === "res.partner") {
            partnerId = thread.id;
        } else if (thread.model === "crm.lead") {
            // For CRM, get partner_id from the opportunity
            try {
                const opportunity = await this.orm.read("crm.lead", [thread.id], ["partner_id"]);
                if (opportunity && opportunity[0] && opportunity[0].partner_id) {
                    partnerId = opportunity[0].partner_id[0];
                } else {
                    this.notification.add("No contact linked to this opportunity.", {
                        type: "warning",
                    });
                    return;
                }
            } catch (error) {
                console.error("[Chatter] Error reading opportunity:", error);
                this.notification.add("Error reading opportunity. Please try again.", {
                    type: "danger",
                });
                return;
            }
        }
        
        if (!partnerId) {
            return;
        }
        
        // Get WhatsApp gateway for this partner
        try {
            // Find WhatsApp gateway channel for this partner
            const gatewayChannels = await this.orm.searchRead(
                "res.partner.gateway.channel",
                [
                    ["partner_id", "=", partnerId],
                    ["gateway_id.gateway_type", "=", "whatsapp"]
                ],
                ["gateway_id", "gateway_token"],
                { limit: 1 }
            );
            
            if (gatewayChannels.length > 0) {
                const gatewayChannel = gatewayChannels[0];
                const gatewayId = gatewayChannel.gateway_id[0];
                
                // Get the discuss.channel for this gateway
                const channels = await this.orm.searchRead(
                    "discuss.channel",
                    [
                        ["channel_type", "=", "gateway"],
                        ["gateway_id", "=", gatewayId],
                        ["gateway_channel_token", "=", gatewayChannel.gateway_token]
                    ],
                    ["id"],
                    { limit: 1 }
                );
                
                if (channels.length > 0) {
                    const channelId = channels[0].id;
                    
                    // Hard refresh to WhatsApp discuss app
                    const baseUrl = window.location.origin;
                    const url = `${baseUrl}/web#action=mail_gateway_whatsapp.discuss&active_id=discuss.channel_${channelId}`;
                    window.location.href = url;
                } else {
                    // Channel doesn't exist yet - show message
                    this.notification.add("WhatsApp channel not found. Please send a message first to create the channel.", {
                        type: "warning",
                    });
                }
            } else {
                // No WhatsApp gateway channel found
                this.notification.add("No WhatsApp channel found for this contact.", {
                    type: "warning",
                });
            }
        } catch (error) {
            console.error("[Chatter] Error opening WhatsApp chat:", error);
            this.notification.add("Error opening WhatsApp chat. Please try again.", {
                type: "danger",
            });
        }
    },
    
    /**
     * Open Chat Windows (popup) for the current partner's or CRM opportunity's WhatsApp channel
     */
    async openChatWindows() {
        const thread = this.state.thread;
        if (!thread || (thread.model !== "res.partner" && thread.model !== "crm.lead")) {
            return;
        }
        
        let partnerId = null;
        
        // Get partner_id from thread
        if (thread.model === "res.partner") {
            partnerId = thread.id;
        } else if (thread.model === "crm.lead") {
            // For CRM, get partner_id from the opportunity
            try {
                const opportunity = await this.orm.read("crm.lead", [thread.id], ["partner_id"]);
                if (opportunity && opportunity[0] && opportunity[0].partner_id) {
                    partnerId = opportunity[0].partner_id[0];
                } else {
                    this.notification.add("No contact linked to this opportunity.", {
                        type: "warning",
                    });
                    return;
                }
            } catch (error) {
                console.error("[Chatter] Error reading opportunity:", error);
                this.notification.add("Error reading opportunity. Please try again.", {
                    type: "danger",
                });
                return;
            }
        }
        
        if (!partnerId) {
            return;
        }
        
        try {
            // Find WhatsApp gateway channel for this partner
            const gatewayChannels = await this.orm.searchRead(
                "res.partner.gateway.channel",
                [
                    ["partner_id", "=", partnerId],
                    ["gateway_id.gateway_type", "=", "whatsapp"]
                ],
                ["gateway_id", "gateway_token"],
                { limit: 1 }
            );
            
            if (gatewayChannels.length > 0) {
                const gatewayChannel = gatewayChannels[0];
                const gatewayId = gatewayChannel.gateway_id[0];
                
                // Get the discuss.channel for this gateway
                const channels = await this.orm.searchRead(
                    "discuss.channel",
                    [
                        ["channel_type", "=", "gateway"],
                        ["gateway_id", "=", gatewayId],
                        ["gateway_channel_token", "=", gatewayChannel.gateway_token]
                    ],
                    ["id", "name"],
                    { limit: 1 }
                );
                
                if (channels.length > 0) {
                    const channelId = channels[0].id;
                    
                    // Use getOrFetch to properly load channel data including gateway info
                    const channelThread = await this.store.Thread.getOrFetch({
                        id: channelId,
                        model: "discuss.channel",
                    });
                    
                    if (channelThread) {
                        // Wait for channel info to be fetched (including gateway data)
                        if (channelThread.fetchChannelInfoState !== "fetched") {
                            await channelThread.fetchChannelInfoDeferred;
                        }
                        
                        // Create and open a chat window (popup) for this thread
                        let chatWindow = this.store.ChatWindow.get({ thread: channelThread });
                        if (!chatWindow) {
                            chatWindow = this.store.ChatWindow.insert({ thread: channelThread });
                        }
                        if (chatWindow) {
                            chatWindow.open();
                        }
                    }
                } else {
                    this.notification.add("WhatsApp channel not found. Please send a message first to create the channel.", {
                        type: "warning",
                    });
                }
            } else {
                this.notification.add("No WhatsApp channel found for this contact.", {
                    type: "warning",
                });
            }
        } catch (error) {
            console.error("[Chatter] Error opening Chat Windows:", error);
            this.notification.add("Error opening Chat Windows. Please try again.", {
                type: "danger",
            });
        }
    },
});
