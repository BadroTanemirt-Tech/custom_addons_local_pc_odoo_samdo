/** @odoo-module **/

import {Component, useExternalListener, useState, onWillDestroy, onWillUpdateProps, onMounted, useChildSubEnv, useEffect, useRef} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";
import { Thread } from "@mail/core/common/thread";
import { Composer } from "@mail/core/common/composer";
import { ChannelMemberList } from "@mail/discuss/core/common/channel_member_list";
import { ChatHub } from "@mail/core/common/chat_hub";
import { AutoresizeInput } from "@mail/core/common/autoresize_input";
import { useThreadActions } from "@mail/core/common/thread_actions";
import { user } from "@web/core/user";
import { isMobileOS } from "@web/core/browser/feature_detection";
import { toRaw } from "@odoo/owl";

/**
 * WhatsApp Discuss App Component
 * A separate, isolated discussion interface for WhatsApp only
 */
export class WhatsappDiscussApp extends Component {
    static template = "mail_gateway_whatsapp.whatsapp_discuss_app";
    static components = { Thread, Composer, ChannelMemberList, ChatHub, AutoresizeInput };
    static props = ["*"]; 

    setup() {
        this.store = useState(useService("mail.store"));
        this.user = user;
        this.threadActions = useThreadActions();
        this.root = useRef("root");
        this.state = useState({
            sidebarOpen: true,
            loading: false,
            error: null,
            searchTerm: "",
            membersPanelOpen: false,
        });

        // Set inChatWindow to true so user's messages are aligned to the right
        // and inDiscussApp to true for threadActions
        useChildSubEnv({
            inChatWindow: true,
            inDiscussApp: true,
        });

        // Listen for escape key to close sidebar on mobile
        useExternalListener(window, "keydown", (e) => {
            if (e.key === "Escape" && this.state.sidebarOpen) {
                this.state.sidebarOpen = false;
            }
        });

        // Initialize WhatsApp-only view
        this._initializeWhatsappView();

        this.selectChannel = this.selectChannel.bind(this);

        // Ensure thread is cleared when props update (e.g., when switching from Discuss to WhatsApp)
        onWillUpdateProps(() => {
            this._checkAndClearNonWhatsAppThread();
        });

        // Also check on mount in case component was mounted with a non-WhatsApp thread
        onMounted(async () => {
            this._checkAndClearNonWhatsAppThread();
            
            // Check if we need to refresh after partner creation
            const shouldRefresh = this.props.action?.context?.refresh_after_partner_create || 
                                 this.props.action?.params?.refresh_after_partner_create;
            
            // Force load gateway threads immediately when component mounts
            // This ensures contacts appear right away without needing to click notifications
            // If refreshing after partner creation, reload threads first
            await this._ensureGatewayThreadsLoaded();
            
            // Restore thread from active_id if provided
            this.restoreWhatsappThread(this.props);
        });

        // Watch for store readiness and ensure threads are loaded
        useEffect(() => {
            if (this.store.isReady) {
                // Ensure gateway threads are loaded when store becomes ready
                this._ensureGatewayThreadsLoaded().then(() => {
                    // Restore thread from active_id if provided
                    this.restoreWhatsappThread(this.props);
                });
            }
        }, () => [this.store.isReady]);
        
        // Handle props updates to restore thread
        onWillUpdateProps((nextProps) => {
            if (nextProps) {
                // Check if we need to refresh after partner creation
                const shouldRefresh = nextProps.action?.context?.refresh_after_partner_create || 
                                     nextProps.action?.params?.refresh_after_partner_create;
                if (shouldRefresh) {
                    // Reload gateway threads to show updated contact
                    // Use setTimeout to ensure the refresh happens after the action completes
                    setTimeout(() => {
                        this._ensureGatewayThreadsLoaded().then(() => {
                            this.restoreWhatsappThread(nextProps);
                        });
                    }, 100);
                } else {
                    this.restoreWhatsappThread(nextProps);
                }
            }
        });
        
        // Also try to load threads immediately when gateway is available
        // But only if threads are not already loaded (performance optimization)
        useEffect(() => {
            if (this.store.discuss?.gateway && this.store.isReady) {
                const existingThreads = this.store.discuss.gateway.threads || [];
                const hasLoadedThreads = existingThreads.some(
                    (thread) => thread && thread.gateway?.type === "whatsapp"
                );
                // Only load if we don't have threads already
                if (!hasLoadedThreads) {
                    this._ensureGatewayThreadsLoaded();
                }
            }
        }, () => [this.store.discuss?.gateway, this.store.isReady]);

        // Initialize member list action if thread has members and member panel should be open by default
        useEffect(() => {
            const memberListAction = this.threadActions.actions.find((a) => a.id === "member-list");
            if (!memberListAction) {
                return;
            }
            if (this.store.discuss?.isMemberPanelOpenByDefault) {
                if (!this.threadActions.activeAction) {
                    memberListAction.open();
                } else if (this.threadActions.activeAction === memberListAction) {
                    return; // no-op (already open)
                } else {
                    this.store.discuss.isMemberPanelOpenByDefault = false;
                }
            }
        }, () => [this.currentThread, this.threadActions.actions.find((a) => a.id === "member-list")]);
        
        onWillDestroy(() => {
            // Clear WhatsApp thread when leaving WhatsApp mode
            // This prevents WhatsApp thread from showing in regular Discuss
            if (this.store.discuss) {
                const currentThread = this.store.discuss.thread;
                if (currentThread) {
                    const isWhatsAppChannel = currentThread.channel_type === "gateway" &&
                                             (currentThread.gateway?.type === "whatsapp" ||
                                              (currentThread.gateway_id && 
                                               this.store.Gateway?.records?.[currentThread.gateway_id]?.type === "whatsapp"));
                    if (isWhatsAppChannel) {
                        // Clear WhatsApp thread when leaving WhatsApp mode
                        this.store.discuss.thread = undefined;
                    }
                }
                this.store.discuss.whatsappOnly = false;
            }
        });        
    }

    /**
     * Check and clear thread if it's not a WhatsApp channel
     */
    _checkAndClearNonWhatsAppThread() {
        if (!this.store.discuss?.whatsappOnly) {
            return;
        }

        const currentThread = this.store.discuss.thread;
        if (currentThread) {
            const isWhatsAppChannel = currentThread.gateway?.type === "whatsapp" || 
                                     currentThread.gateway_id?.gateway_type === "whatsapp" ||
                                     (this.store.discuss.gateway?.threads?.includes && 
                                      this.store.discuss.gateway.threads.includes(currentThread));
            
            // If current thread is not a WhatsApp channel, clear it
            if (!isWhatsAppChannel) {
                this.store.discuss.thread = undefined;
            }
        }
    }

    /**
     * Initialize WhatsApp-only discuss view
     */
    _initializeWhatsappView() {
        // Mark this as a WhatsApp-only instance
        this.store.discuss.whatsappOnly = true;

        // Clear current thread if it's not a WhatsApp channel
        this._checkAndClearNonWhatsAppThread();
    }

    /**
     * Ensure gateway threads are loaded
     * This ensures contacts appear immediately when opening WhatsApp app
     */
    async _ensureGatewayThreadsLoaded() {
        // Ensure store is ready before proceeding
        if (!this.store.isReady) {
            // Wait a bit for store to be ready
            await new Promise(resolve => setTimeout(resolve, 100));
            if (!this.store.isReady) {
                return;
            }
        }
        
        // Initialize gateway if not already initialized
        if (!this.store.discuss?.gateway) {
            // Try to initialize gateway
            if (!this.store.discuss.gateway) {
                this.store.discuss.gateway = {};
            }
            if (!this.store.discuss.gateway.threads) {
                this.store.discuss.gateway.threads = [];
            }
        }
        
        // Check if we already have WhatsApp threads loaded
        // If we have threads and they have proper data, skip reloading
        const existingThreads = this.store.discuss.gateway.threads || [];
        const hasWhatsAppThreads = existingThreads.some(
            (thread) => thread && thread.gateway?.type === "whatsapp" && thread.id
        );
        
        // If we already have threads loaded, check if they have phone numbers
        // If they do, we can skip the expensive RPC calls
        if (hasWhatsAppThreads && existingThreads.length > 0) {
            // Check if threads already have phone_number set (from _to_store)
            const threadsWithData = existingThreads.filter(
                (thread) => thread && thread.gateway?.type === "whatsapp" && 
                           (thread.phone_number || thread.gateway_channel_token)
            );
            // If most threads have data, skip reloading (performance optimization)
            if (threadsWithData.length > 0 && threadsWithData.length >= existingThreads.length * 0.8) {
                // Threads are already loaded with data, no need to reload
                return;
            }
        }
        
        // Mark discuss as active to ensure channels are fetched
        if (!this.store.discuss.isActive) {
            this.store.discuss.isActive = true;
        }
        
        // Try using controller endpoint first (more reliable for gateway channels)
        try {
            // First, get WhatsApp gateway IDs
            const orm = this.env.services.orm;
            const whatsappGateways = await orm.search(
                "mail.gateway",
                [["gateway_type", "=", "whatsapp"]],
                { limit: 10 }
            );
            
            if (whatsappGateways.length === 0) {
                // No WhatsApp gateways found
                return;
            }
            
            // Then, search for channels with those gateway IDs
            // Use a more efficient query by fetching only necessary fields
            const channels = await orm.searchRead(
                "discuss.channel",
                [
                    ["channel_type", "=", "gateway"],
                    ["gateway_id", "in", whatsappGateways]
                ],
                [
                    "id", "name", "display_name", "gateway_id", 
                    "gateway_channel_token", "channel_member_ids", 
                    "avatar_cache_key"
                ],
                { 
                    limit: 100
                    // Note: Cannot order by message_ids as it's a computed field
                    // Ordering will be handled by the store after data is loaded
                }
            );
            
            // Collect all member IDs from all channels
            const allMemberIds = [];
            const channelMemberMap = {};
            for (const channel of channels) {
                if (channel.channel_member_ids && channel.channel_member_ids.length > 0) {
                    channelMemberMap[channel.id] = channel.channel_member_ids;
                    allMemberIds.push(...channel.channel_member_ids);
                }
            }
            
            // Get all members in one batch read (read doesn't accept limit parameter)
            const members = allMemberIds.length > 0 ? await orm.read(
                "discuss.channel.member",
                allMemberIds,
                ["channel_id", "partner_id"]
            ) : [];
            
            // Build channel to partner mapping (excluding current user)
            const channelPartnerMap = {};
            const partnerIds = [];
            const currentUserPartnerId = this.store.self?.partner_id?.id;
            
            for (const member of members) {
                if (member.partner_id && member.partner_id[0]) {
                    const pid = member.partner_id[0];
                    const channelId = member.channel_id && member.channel_id[0];
                    
                    // Exclude current user's partner - get the contact partner
                    if (channelId && pid !== currentUserPartnerId) {
                        if (!channelPartnerMap[channelId]) {
                            channelPartnerMap[channelId] = pid;
                            partnerIds.push(pid);
                        }
                    }
                }
            }
            
            // Get partner phone numbers for channels
            const uniquePartnerIds = [...new Set(partnerIds)];
            const partners = uniquePartnerIds.length > 0 ? await orm.searchRead(
                "res.partner",
                [["id", "in", uniquePartnerIds]],
                ["id", "mobile", "phone"],
                { limit: 100 }
            ) : [];
            
            const partnerPhoneMap = {};
            for (const partner of partners) {
                // Get phone number from mobile or phone field, ensuring it's not empty
                const phone = partner.mobile || partner.phone || null;
                // Only set if phone is a valid string (not empty, not just "+")
                if (phone && typeof phone === 'string' && phone.trim() && phone.trim() !== '+') {
                    partnerPhoneMap[partner.id] = phone.trim();
                }
            }
            
            if (channels.length > 0) {
                // Use store.insert to properly add channels with all their data
                // This ensures they are formatted correctly for the store
                const storeData = {
                    "discuss.channel": channels.map((channelData) => {
                        const partnerId = channelPartnerMap[channelData.id] || null;
                        const phoneNumber = partnerId ? partnerPhoneMap[partnerId] : null;
                        // Fallback to gateway_channel_token only if it's a valid number (not empty, not just "+")
                        let finalPhoneNumber = phoneNumber;
                        if (!finalPhoneNumber && channelData.gateway_channel_token) {
                            const token = String(channelData.gateway_channel_token).trim();
                            // Only use token if it's a valid number (has digits and is not just "+")
                            if (token && token !== '+' && /\d/.test(token)) {
                                // Add + prefix if not already present
                                finalPhoneNumber = token.startsWith('+') ? token : `+${token}`;
                            }
                        }
                        return {
                            id: channelData.id,
                            name: channelData.name,
                            display_name: channelData.display_name,
                            channel_type: "gateway",
                            gateway: channelData.gateway_id ? {
                                id: channelData.gateway_id[0],
                                type: "whatsapp",
                                name: channelData.gateway_id[1] || "WhatsApp",
                            } : undefined,
                            gateway_id: channelData.gateway_id ? channelData.gateway_id[0] : undefined,
                            gateway_channel_token: channelData.gateway_channel_token,
                            channel_member_ids: channelData.channel_member_ids || [],
                            avatar_cache_key: channelData.avatar_cache_key,
                            phone_number: finalPhoneNumber || null,
                        };
                    }),
                };
                this.store.insert(storeData);
                
                // After inserting, get the threads and add them to gateway.threads
                // This ensures they appear in the sidebar
                const insertedThreads = channels.map((channelData) => {
                    return this.store.Thread.get({ model: "discuss.channel", id: channelData.id });
                }).filter(Boolean);
                
                // Ensure gateway.threads exists
                if (!this.store.discuss.gateway) {
                    this.store.discuss.gateway = {};
                }
                if (!this.store.discuss.gateway.threads) {
                    this.store.discuss.gateway.threads = [];
                }
                
                // Add threads to gateway.threads if not already present
                for (const thread of insertedThreads) {
                    if (thread && !this.store.discuss.gateway.threads.includes(thread)) {
                        this.store.discuss.gateway.threads.push(thread);
                    }
                }
            }
        } catch (error) {
            console.warn("[WhatsApp Discuss] Error loading gateway threads via RPC:", error);
            
            // Fallback: try fetchData if RPC fails
            // This will load all gateway channels, then we filter for WhatsApp in the getter
            if (this.store.isReady) {
                try {
                    await this.store.fetchData({
                        init_messaging: {
                            channel_types: ["gateway"],
                        },
                    });
                    // After fetchData, filter and update gateway threads
                    // Wait a bit for threads to be inserted into store
                    await new Promise(resolve => setTimeout(resolve, 100));
                    
                    const allGatewayThreads = Object.values(this.store.Thread.records || {}).filter(
                        (thread) => thread && 
                                   thread.model === "discuss.channel" &&
                                   thread.channel_type === "gateway" && 
                                   (thread.gateway?.type === "whatsapp" || 
                                    (thread.gateway_id && 
                                     this.store.Gateway?.records?.[thread.gateway_id]?.type === "whatsapp"))
                    );
                    if (allGatewayThreads.length > 0) {
                        // Initialize gateway threads if not exists
                        if (!this.store.discuss.gateway) {
                            this.store.discuss.gateway = {};
                        }
                        if (!this.store.discuss.gateway.threads) {
                            this.store.discuss.gateway.threads = [];
                        }
                        // Add WhatsApp threads to gateway threads list
                        for (const thread of allGatewayThreads) {
                            if (thread && !this.store.discuss.gateway.threads.includes(thread)) {
                                this.store.discuss.gateway.threads.push(thread);
                            }
                        }
                    }
                } catch (fetchError) {
                    console.warn("[WhatsApp Discuss] Error loading gateway threads via fetchData:", fetchError);
                }
            }
        }
    }

    /**
     * Getter for thread - required by threadActions
     * Returns current thread if it's a WhatsApp channel
     */
    get thread() {
        return this.currentThread;
    }

    /**
     * Getter for thread - required by threadActions
     * Returns current thread if it's a WhatsApp channel
     */
    get thread() {
        return this.currentThread;
    }

    /**
     * Getter for current thread - only returns if it's a WhatsApp channel
     */
    get currentThread() {
        const thread = this.store.discuss?.thread;
        if (!thread) {
            return undefined;
        }
        
        // Check if thread is a WhatsApp channel
        const isWhatsAppChannel = thread.gateway?.type === "whatsapp" || 
                                 thread.gateway_id?.gateway_type === "whatsapp" ||
                                 (this.store.discuss?.gateway?.threads?.includes && 
                                  this.store.discuss.gateway.threads.includes(thread));
        
        if (!isWhatsAppChannel && this.store.discuss?.whatsappOnly) {
            // Thread is not a WhatsApp channel but we're in WhatsApp mode, clear it
            this._checkAndClearNonWhatsAppThread();
            return undefined;
        }
        
        // phone_number is already set in _to_store from Python side
        // If not available, fallback to gateway_channel_token with + prefix
        // But only if gateway_channel_token is a valid number (not empty, not just "+")
        if (thread && !thread.phone_number && thread.gateway_channel_token) {
            const token = String(thread.gateway_channel_token).trim();
            // Only use token if it's a valid number (has digits and is not just "+")
            if (token && token !== '+' && /\d/.test(token)) {
                // Add + prefix if not already present
                thread.phone_number = token.startsWith('+') ? token : `+${token}`;
            }
        }
        
        return thread;
    }

    /**
     * Getter for WhatsApp channels with search filtering
     * Note: Access state.searchTerm directly to ensure reactivity
     * This getter is called during template rendering, so reactivity should work
     */
    get whatsappChannels() {
        // Access state.searchTerm first to ensure reactivity tracking
        // Force reactivity by accessing the property directly without optional chaining
        const searchTerm = this.state.searchTerm || "";
        
        // Also access threads to ensure reactivity on threads changes
        const allThreads = this.store.discuss?.gateway?.threads || [];
        
        // Filter only WhatsApp channels
        let filtered = allThreads.filter(
            (channel) => {
                // Check if channel is WhatsApp gateway
                return channel?.gateway?.type === "whatsapp" ||
                       (channel?.gateway_id && 
                        this.store.Gateway?.records?.[channel.gateway_id]?.type === "whatsapp");
            }
        );
        
        // Apply search filter if search term exists
        if (searchTerm && typeof searchTerm === 'string' && searchTerm.trim()) {
            const searchLower = searchTerm.toLowerCase().trim();
            // Remove non-digit characters for phone number search
            const searchDigits = searchLower.replace(/\D/g, "");
            
            filtered = filtered.filter((channel) => {
                // Search by display name or name
                const displayName = (channel.displayName || channel.name || "").toLowerCase();
                if (displayName.includes(searchLower)) {
                    return true;
                }
                
                // Search by phone number (phone_number field)
                if (channel.phone_number) {
                    const phoneStr = String(channel.phone_number).toLowerCase();
                    const phoneDigits = phoneStr.replace(/\D/g, "");
                    // Check if search digits match phone digits (partial match)
                    if (phoneDigits && searchDigits && 
                        (phoneDigits.includes(searchDigits) || searchDigits.includes(phoneDigits))) {
                        return true;
                    }
                    // Also check if search term is in full phone string
                    if (phoneStr.includes(searchLower)) {
                        return true;
                    }
                }
                
                // Search by gateway_channel_token (fallback)
                if (channel.gateway_channel_token) {
                    const token = String(channel.gateway_channel_token).toLowerCase();
                    const tokenDigits = token.replace(/\D/g, "");
                    if (tokenDigits && searchDigits && 
                        (tokenDigits.includes(searchDigits) || searchDigits.includes(tokenDigits))) {
                        return true;
                    }
                    if (token.includes(searchLower)) {
                        return true;
                    }
                }
                
                return false;
            });
        }
        
        return filtered;
    }
    
    /**
     * Handle search input changes
     */
    onSearchInput(ev) {
        // Update search term directly - useState handles reactivity automatically
        // Access state object directly to ensure reactivity tracking
        this.state.searchTerm = ev.target.value || "";
    }
    
    /**
     * Clear search
     */
    clearSearch() {
        this.state.searchTerm = "";
    }
    
    /**
     * Rename thread (channel name)
     * For gateway channels, this updates the channel name
     */
    async renameThread(name) {
        const thread = this.currentThread;
        if (!thread) {
            return;
        }
        
        const newName = name.trim();
        if (newName && newName !== thread.displayName) {
            // For gateway channels, update the channel name
            if (thread.channel_type === "gateway") {
                try {
                    await this.store.env.services.orm.call(
                        "discuss.channel",
                        "channel_rename",
                        [[thread.id]],
                        { name: newName }
                    );
                    // Update thread name in store
                    thread.name = newName;
                } catch (error) {
                    console.error("[WhatsApp Discuss] Error renaming thread:", error);
                }
            }
        }
    }

    toggleSidebar(ev) {
        // Prevent default button behavior
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        this.state.sidebarOpen = !this.state.sidebarOpen;
    }

    selectChannel(channel) {
        if (!channel) {
            return;
        }
        
        // Set thread in discuss - this will display the chat in the main area
        // Do NOT open chat window automatically - only open from messaging menu (notifications)
        if (channel.setAsDiscussThread) {
            channel.setAsDiscussThread(true);
        } else {
            this.store.discuss.thread = channel;
        }
        
        // Mark thread as seen
        if (channel.markAsSeen) {
            channel.markAsSeen();
        }
    }

    /**
     * Toggle members panel
     */
    toggleMembersPanel(ev) {
        if (ev) {
            ev.preventDefault();
            ev.stopPropagation();
        }
        this.state.membersPanelOpen = !this.state.membersPanelOpen;
    }

    /**
     * Open channel invite panel
     */
    openChannelInvitePanel({ keepPrevious } = {}) {
        // This will be handled by the ChannelMemberList component
        // We can add invite functionality later if needed
    }

    /**
     * Get active_id from props (context or params)
     */
    getActiveId(props) {
        if (!props || !props.action) {
            return null;
        }
        return (
            props.action.context?.active_id ??
            props.action.params?.active_id ??
            null
        );
    }

    /**
     * Parse active_id string to [model, id]
     */
    parseActiveId(rawActiveId) {
        if (!rawActiveId) {
            return [null, null];
        }
        if (typeof rawActiveId === "number") {
            return ["discuss.channel", rawActiveId];
        }
        if (typeof rawActiveId === "string") {
            const parts = rawActiveId.split("_");
            if (parts.length === 2) {
                return [parts[0], parseInt(parts[1])];
            }
        }
        return [null, null];
    }

           /**
            * Restore WhatsApp thread from active_id in props
            */
           async restoreWhatsappThread(props) {
               const rawActiveId = this.getActiveId(props);
               
               if (!rawActiveId) {
                   return;
               }

        const [model, id] = this.parseActiveId(rawActiveId);
        if (!model || !id) {
            return;
        }

        // Only process discuss.channel threads
        if (model !== "discuss.channel") {
            return;
        }

        // Wait for store to be ready
        if (!this.store.isReady) {
            // Retry after a delay
            setTimeout(() => this.restoreWhatsappThread(props), 500);
            return;
        }

        try {
            // Check if thread already exists in store first (performance optimization)
            let activeThread = this.store.Thread.get({ model, id });
            
            // If thread doesn't exist or needs refresh, load it
            if (!activeThread || props?.action?.context?.refresh_after_partner_create || 
                props?.action?.params?.refresh_after_partner_create) {
                // Only reload threads if we need to refresh after partner creation
                if (props?.action?.context?.refresh_after_partner_create || 
                    props?.action?.params?.refresh_after_partner_create) {
                    await this._ensureGatewayThreadsLoaded();
                }
                
                // Get or fetch the thread (with minimal delay)
                activeThread = await this.store.Thread.getOrFetch({ model, id });
            }
            
            if (activeThread) {
                // Verify it's a WhatsApp channel - multiple checks
                const isWhatsAppChannel = 
                    (activeThread.channel_type === "gateway" && 
                     (activeThread.gateway?.type === "whatsapp" || 
                      activeThread.gateway_id?.gateway_type === "whatsapp" ||
                      (activeThread.gateway_id && 
                       this.store.discuss?.gateway?.threads?.some(t => 
                           t.id === activeThread.id && 
                           (t.gateway?.type === "whatsapp" || t.gateway_id?.gateway_type === "whatsapp")
                       ))));
                
                if (isWhatsAppChannel) {
                    // Ensure we're in WhatsApp mode
                    this.store.discuss.whatsappOnly = true;
                    
                    // Set as discuss thread with WhatsApp-specific handling
                    if (activeThread.setAsDiscussThread) {
                        activeThread.setAsDiscussThread(true);
                    } else {
                        this.store.discuss.thread = activeThread;
                    }
                } else {
                    // If it's not a WhatsApp channel, try to fetch gateway data
                    console.warn("[WhatsApp Discuss] Thread is not recognized as WhatsApp channel, attempting to verify...");
                    // Force reload thread data
                    const reloadedThread = await this.store.Thread.getOrFetch({ model, id, force: true });
                    if (reloadedThread && reloadedThread.channel_type === "gateway") {
                        this.store.discuss.whatsappOnly = true;
                        reloadedThread.setAsDiscussThread?.(true) || (this.store.discuss.thread = reloadedThread);
                    }
                }
            }
        } catch (error) {
            console.warn("[WhatsApp Discuss] Error restoring thread:", error);
            // Retry once after error
            setTimeout(() => this.restoreWhatsappThread(props), 1000);
        }
    }
}