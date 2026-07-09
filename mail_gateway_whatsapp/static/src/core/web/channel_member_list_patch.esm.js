/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { ChannelMemberList } from "@mail/discuss/core/common/channel_member_list";
import { useService } from "@web/core/utils/hooks";

patch(ChannelMemberList.prototype, {
    setup() {
        super.setup(...arguments);
        this.actionService = useService("action");
    },
    
    /**
     * Override onClickAvatar to handle gateway channels differently
     * For WhatsApp gateway channels with partners, open partner form instead of user popover
     */
    onClickAvatar(ev, member) {
        if (!this.canOpenChatWith(member)) {
            return;
        }
        
        if (!member?.persona) {
            return;
        }
        
        // Get persona info
        const persona = member.persona;
        const personaType = persona.type;
        const personaId = persona.id;
        const userId = persona.userId;
        
        // Check if this is a WhatsApp gateway channel
        const isGatewayChannel = this.props.thread?.channel_type === "gateway";
        const isWhatsAppChannel = isGatewayChannel && 
                                 (this.props.thread?.gateway?.type === "whatsapp" ||
                                  (this.props.thread?.gateway_id && 
                                   this.store.Gateway?.records?.[this.props.thread.gateway_id]?.type === "whatsapp"));
        
        // For WhatsApp gateway channels, always try to open partner form
        if (isWhatsAppChannel) {
            // If persona is a partner, open partner form directly
            if (personaType === "partner" && personaId && typeof personaId === 'number' && personaId > 0) {
                ev.preventDefault();
                ev.stopPropagation();
                
                this.actionService.doAction({
                    type: "ir.actions.act_window",
                    res_model: "res.partner",
                    res_id: personaId,
                    views: [[false, "form"]],
                    context: {
                        refresh_whatsapp_after_save: true,
                    },
                });
                return;
            }
            
            // If persona is a user, check if userId is valid
            // If userId is valid number, use default behavior (user popover via avatarCard)
            // But check if avatarCard exists first (from original patch)
            if (personaType === "user" && userId && typeof userId === 'number' && userId > 0) {
                // Only use default behavior if avatarCard exists (from original patch)
                if (this.avatarCard) {
                    // Use original patch behavior (opens user popover)
                    if (!this.avatarCard.isOpen) {
                        this.avatarCard.open(ev.currentTarget, {
                            id: userId,
                        });
                    }
                    return;
                }
            }
            
            // If userId is not valid, try to open partner form using personaId
            if (personaId && typeof personaId === 'number' && personaId > 0) {
                ev.preventDefault();
                ev.stopPropagation();
                
                this.actionService.doAction({
                    type: "ir.actions.act_window",
                    res_model: "res.partner",
                    res_id: personaId,
                    views: [[false, "form"]],
                    context: {
                        refresh_whatsapp_after_save: true,
                    },
                });
                return;
            }
        }
        
        // For non-WhatsApp channels, check if userId is valid before using default behavior
        // This prevents the "id is not a number" error
        if (userId && typeof userId === 'number' && userId > 0) {
            // Use default behavior (user popover via avatarCard)
            if (this.avatarCard) {
                if (!this.avatarCard.isOpen) {
                    this.avatarCard.open(ev.currentTarget, {
                        id: userId,
                    });
                }
                return;
            }
            // If avatarCard doesn't exist, fall back to partner form
        }
        
        // Fallback: if userId is not valid, try to open partner form
        if (personaType === "partner" && personaId && typeof personaId === 'number' && personaId > 0) {
            ev.preventDefault();
            ev.stopPropagation();
            
            this.actionService.doAction({
                type: "ir.actions.act_window",
                res_model: "res.partner",
                res_id: personaId,
                views: [[false, "form"]],
                context: {
                    refresh_whatsapp_after_save: true,
                },
            });
        }
    },
});

