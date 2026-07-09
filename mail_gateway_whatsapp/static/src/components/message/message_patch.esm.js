import {Message} from "@mail/core/common/message";
import {patch} from "@web/core/utils/patch";
import {url} from "@web/core/utils/urls";
import {markEventHandled} from "@web/core/utils/misc";
import {_t} from "@web/core/l10n/translation";

patch(Message.prototype, {
    /**
     * Helper to check if a persona is the current user (self)
     */
    _isSelfPersona(persona) {
        if (!persona || !this.store?.self) {
            return false;
        }
        
        const self = this.store.self;
        const personaId = persona.id;
        const personaType = persona.type;
        const selfId = self.id;
        const selfType = self.type;
        
        // Use eq method if available
        if (persona.eq && self) {
            const result = persona.eq(self);
            if (result) return true;
        }
        
        // Manual comparison by type and id
        if (personaType === selfType && personaId === selfId) {
            return true;
        }
        
        return false;
    },
    
    /**
     * Helper to open contact (partner or guest) action
     * For partners: Opens navigation wizard with Contacts/Lead options
     * For guests: Opens guest manage wizard
     */
    async _openContactAction(persona) {
        console.log("[WhatsApp] _openContactAction called with:", {
            persona: persona,
            id: persona?.id,
            type: persona?.type,
            name: persona?.name,
        });
        
        if (!persona || !persona.id) {
            console.log("[WhatsApp] _openContactAction: No persona or no id");
            return false;
        }
        
        // Don't open self's contact
        if (this._isSelfPersona(persona)) {
            console.log("[WhatsApp] _openContactAction: Skipping self persona");
            return false;
        }
        
        console.log("[WhatsApp] _openContactAction: Opening for type:", persona.type, "id:", persona.id);
        
        // For PARTNERS: Verify the partner exists in database, then open navigation wizard
        if (persona.type === "partner") {
            try {
                // Verify the partner exists in res.partner table
                const partnerData = await this.env.services.orm.searchRead(
                    "res.partner",
                    [["id", "=", persona.id]],
                    ["id", "name"],
                    { limit: 1 }
                );
                
                if (partnerData && partnerData.length > 0) {
                    console.log("[WhatsApp] Partner verified, opening navigation wizard:", persona.id);
            this.env.services.action.doAction({
                        name: _t("Navigate to"),
                type: "ir.actions.act_window",
                        res_model: "whatsapp.navigation.wizard",
                        context: {
                            default_partner_id: persona.id,
                        },
                views: [[false, "form"]],
                        target: "new",
            });
            return true;
                } else {
                    console.log("[WhatsApp] Partner not found in database, treating as guest");
                    // Partner doesn't exist, treat as unlinked contact
                    if (this.env.services.notification) {
                        this.env.services.notification.add(
                            _t("This contact is not linked to any Contact. Please link it first."),
                            { type: "warning" }
                        );
                    }
                    return false;
                }
            } catch (error) {
                console.error("[WhatsApp] Error verifying partner:", error);
                return false;
            }
        }
        
        // For GUESTS: Open guest manage wizard (to link or manage)
        if (persona.type === "guest") {
            console.log("[WhatsApp] Opening guest manage wizard for id:", persona.id);
            this.env.services.action.doAction({
                name: _t("Manage Contact"),
                type: "ir.actions.act_window",
                res_model: "mail.guest.manage",
                views: [[false, "form"]],
                target: "new",
                context: {
                    default_guest_id: persona.id,
                },
            });
            return true;
        }
        
        console.log("[WhatsApp] _openContactAction: Unknown type, not opening");
        return false;
    },
    
    /**
     * Check if author is clickable - extended for gateway channels
     * to allow clicking on partner/guest names even without user accounts
     */
    hasAuthorClickable() {
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        
        // For gateway channels, ALWAYS make author clickable for non-self messages
        // This allows users to click on sender names to create/link contacts
        if (isGatewayChannel && !this.message.isSelfAuthored) {
            return true;
        }
        
        // Fall back to default behavior (requires userId)
        return super.hasAuthorClickable ? super.hasAuthorClickable() : false;
    },
    
    /**
     * Handle click on author - extended for gateway channels
     * to open partner form or guest management wizard
     */
    async onClickAuthor(ev) {
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        const author = this.message.author;
        
        // Only handle gateway channel clicks for non-self messages
        if (isGatewayChannel && !this.message.isSelfAuthored) {
            markEventHandled(ev, "Message.ClickAuthor");
            
            // Debug logging
            console.log("[WhatsApp] onClickAuthor - Debug info:", {
                author: author ? { id: author.id, type: author.type, name: author.name } : null,
                self: this.store?.self ? { id: this.store.self.id, type: this.store.self.type, name: this.store.self.name } : null,
                isSelfAuthored: this.message.isSelfAuthored,
            });
            
            // Case 1: Author is available and NOT self - try to open it
            if (author && author.id && !this._isSelfPersona(author)) {
                if (await this._openContactAction(author)) {
                    return;
                }
            }
            
            // Case 2: Try to find from channel correspondent (singular - for 1-on-1 chats)
            const correspondent = this.props.thread?.correspondent;
            
            if (correspondent?.persona && !this._isSelfPersona(correspondent.persona)) {
                if (await this._openContactAction(correspondent.persona)) {
                    return;
                }
            }
            
            // Case 2b: Try correspondents array
            const correspondentsArray = this.props.thread?.correspondents || [];
            const channelName = this.props.thread?.displayName || this.props.thread?.name || "";
            
            // PRIORITY 1: Find a GUEST first (WhatsApp contacts should be guests)
            for (const corr of correspondentsArray) {
                const persona = corr?.persona;
                if (persona?.type === "guest" && persona.id) {
                    if (await this._openContactAction(persona)) {
                        return;
                    }
                }
            }
            
            // PRIORITY 2: Find a correspondent whose name matches the channel name
            for (const corr of correspondentsArray) {
                const persona = corr?.persona;
                if (!persona || !persona.id) continue;
                
                const personaName = persona.name || "";
                if (personaName && channelName && personaName.toLowerCase() === channelName.toLowerCase()) {
                    if (await this._openContactAction(persona)) {
                        return;
                    }
                }
            }
            
            // PRIORITY 3: If only ONE correspondent, use it
            if (correspondentsArray.length === 1) {
                const persona = correspondentsArray[0]?.persona;
                if (persona && persona.id) {
                    if (await this._openContactAction(persona)) {
                        return;
                    }
                }
            }
            
            // Case 3: Try to find non-self persona from channel members
            const channelMembers = this.props.thread?.channelMembers || [];
            
            // PRIORITY 1: Find a GUEST member
            for (const member of channelMembers) {
                const persona = member.persona;
                if (!persona || !persona.id) continue;
                if (persona.type !== "guest") continue;
                if (this._isSelfPersona(persona)) continue;
                
                if (await this._openContactAction(persona)) {
                    return;
                }
            }
            
            // PRIORITY 2: Find a member matching the channel name
            for (const member of channelMembers) {
                const persona = member.persona;
                if (!persona || !persona.id) continue;
                if (this._isSelfPersona(persona)) continue;
                
                const personaName = persona.name || "";
                if (personaName && channelName && personaName.toLowerCase() === channelName.toLowerCase()) {
                    if (await this._openContactAction(persona)) {
                        return;
                    }
                }
            }
            
            // PRIORITY 3: If only 2 members (self + other), use the other
            const nonSelfMembers = channelMembers.filter(m => m.persona && !this._isSelfPersona(m.persona));
            if (nonSelfMembers.length === 1) {
                const persona = nonSelfMembers[0].persona;
                if (await this._openContactAction(persona)) {
                    return;
                }
            }
            
            // Case 4: Last resort - try author by ID
            if (author && author.id) {
                const selfId = this.store?.self?.id;
                const selfType = this.store?.self?.type;
                
                if (selfId !== author.id || selfType !== author.type) {
                    if (await this._openContactAction(author)) {
                        return;
                    }
                }
            }
            
            // Case 5: No valid contact found
            if (this.env.services.notification) {
                this.env.services.notification.add(
                    _t("Cannot find contact information for this message sender."),
                    { type: "warning" }
                );
            }
            return;
        }
        
        // Default behavior for users with userId (opens avatar card)
        if (super.onClickAuthor) {
            super.onClickAuthor(ev);
        }
    },
    
    /**
     * Get author CSS classes - extended for gateway channels
     */
    getAuthorAttClass() {
        const baseClass = super.getAuthorAttClass ? super.getAuthorAttClass() : {};
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        
        // For gateway channels, make all non-self author names clickable
        if (isGatewayChannel && !this.message.isSelfAuthored) {
            return {
                ...baseClass,
                "cursor-pointer o-hover-text-underline": true,
            };
        }
        
        return baseClass;
    },
    
    get shouldDisplayAuthorName() {
        // For gateway channels (like WhatsApp), always show author name for incoming messages
        // This allows users to see who sent the message (especially for partners)
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        const isWhatsAppMessage = this.message.gateway_type === "whatsapp" || 
                                   this.message.gateway_type?.includes?.("whatsapp");
        
        if (isGatewayChannel && isWhatsAppMessage) {
            // Always show author name for incoming messages (not self-authored)
            // This ensures the contact name appears in the conversation
            if (!this.message.isSelfAuthored) {
                return true;
            }
            // For self-authored messages in gateway channels, don't show name (like in chat)
            return false;
        }
        
        // For gateway channels even without whatsapp gateway_type, show author name
        if (isGatewayChannel && !this.message.isSelfAuthored) {
            return true;
        }
        
        return super.shouldDisplayAuthorName;
    },
    
    get authorName() {
        // For gateway channels, try to get the name from the thread/channel if author name is not available
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        
        if (isGatewayChannel && !this.message.isSelfAuthored) {
            // First try to get author name from message
            if (this.message.author?.name) {
                return this.message.author.name;
            }
            // Fallback to thread/channel name (which is usually the contact name)
            if (this.props.thread?.displayName) {
                return this.props.thread.displayName;
            }
        }
        
        return super.authorName;
    },
    
    getAvatarContainerAttClass() {
        // Don't hide avatar container - let it appear on the right side for right-aligned messages
        // The template already handles positioning with justify-content-end
        return super.getAvatarContainerAttClass();
    },
    
    get authorAvatarAttClass() {
        // Don't hide avatar - let it appear on the right side for right-aligned messages
        return super.authorAvatarAttClass;
    },
    
    get authorAvatarUrl() {
        const isWhatsAppMessage = this.message.gateway_type && 
                                   (this.message.gateway_type === "whatsapp" || 
                                    this.message.gateway_type.includes?.("whatsapp"));
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        
        if (isWhatsAppMessage || isGatewayChannel) {
            const author = this.message.author;
            
            // If author exists and has a valid type (partner or guest), use their avatar
            if (author) {
                const authorType = author.type;
                if (authorType === "partner" || authorType === "guest") {
                    // Use the author's avatar URL from Persona model
                    if (author.avatarUrl) {
                        return author.avatarUrl;
                    }
                    // Fallback to super which also handles partner/guest avatars
                    return super.authorAvatarUrl;
                }
            }
            
            // For incoming messages without proper author, try to use correspondent's avatar
            // This ensures the avatar matches the sidebar (contact's profile picture)
            if (!this.message.isSelfAuthored) {
                // Try correspondent's avatar first (same as sidebar)
                const correspondent = this.props.thread?.correspondent;
                if (correspondent?.persona?.avatarUrl) {
                    return correspondent.persona.avatarUrl;
                }
                // Fallback to thread/channel avatar
                if (this.props.thread?.avatarUrl) {
                    return this.props.thread.avatarUrl;
                }
            }
            
            // Last resort: show WhatsApp icon for messages without identifiable author
            return url("/mail_gateway_whatsapp/static/description/icon.png");
        }
        
        return super.authorAvatarUrl;
    },
});
