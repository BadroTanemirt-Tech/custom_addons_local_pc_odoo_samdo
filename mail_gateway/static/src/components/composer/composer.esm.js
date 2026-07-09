import {Composer} from "@mail/core/common/composer";
import {_t} from "@web/core/l10n/translation";
import {patch} from "@web/core/utils/patch";
import {prettifyMessageContent} from "@mail/utils/common/format";
import {useState} from "@odoo/owl";

// Global cooldown state for WhatsApp messages (3 seconds)
let lastWhatsAppSendTime = 0;
const WHATSAPP_COOLDOWN_MS = 3000;

patch(Composer.prototype, {
    setup() {
        super.setup();
        // Track cooldown state for UI
        this.gatewayCooldown = useState({ active: false, remaining: 0 });
    },
    /**
     * Check if this is a WhatsApp gateway composer
     * Works for both chatter (props.type === "gateway") and discuss channel (thread.channel_type === "gateway")
     */
    _isWhatsAppGateway() {
        // Check chatter gateway composer
        if (this.props.type === "gateway") {
            return true;
        }
        // Check discuss channel gateway
        if (this.thread?.channel_type === "gateway") {
            return true;
        }
        // Check discuss channel model
        if (this.thread?.model === "discuss.channel" && this.thread?.gateway) {
            return true;
        }
        return false;
    },
    get SEND_TEXT() {
        if (this._isWhatsAppGateway() && !this.props.composer?.message) {
            if (this.gatewayCooldown?.active) {
                return _t("Wait %s...", this.gatewayCooldown.remaining);
            }
            return _t("Send");
        }
        return super.SEND_TEXT;
    },
    get placeholder() {
        if (
            this.thread?.model !== "discuss.channel" &&
            !this.props.placeholder &&
            this._isWhatsAppGateway()
        ) {
            return _t("Send a message to a WhatsApp...");
        }
        return super.placeholder;
    },
    get isSendButtonDisabled() {
        const isSendButtonDisabled = super.isSendButtonDisabled;
        
        // Add cooldown check for gateway (both chatter and discuss channel)
        if (this._isWhatsAppGateway() && this.gatewayCooldown?.active) {
            return true;
        }
        
        // For chatter gateway type only
        if (this.props.type === "gateway") {
            return isSendButtonDisabled || !this.thread?.gateway_notifications?.length;
        }
        
            return isSendButtonDisabled;
    },
    /**
     * Start cooldown timer for WhatsApp messages
     */
    _startGatewayCooldown() {
        const now = Date.now();
        lastWhatsAppSendTime = now;
        this.gatewayCooldown.active = true;
        this.gatewayCooldown.remaining = 3;
        
        // Show notification about cooldown
        if (this.env.services.notification) {
            this.env.services.notification.add(
                _t("Please wait 3 seconds before sending another message"),
                {
                    type: "info",
                    sticky: false,
                    className: "o_whatsapp_cooldown_notification",
                }
            );
        }
        
        const updateTimer = () => {
            const elapsed = Date.now() - lastWhatsAppSendTime;
            const remaining = Math.ceil((WHATSAPP_COOLDOWN_MS - elapsed) / 1000);
            
            if (remaining <= 0) {
                this.gatewayCooldown.active = false;
                this.gatewayCooldown.remaining = 0;
            } else {
                this.gatewayCooldown.remaining = remaining;
                setTimeout(updateTimer, 500);
            }
        };
        
        setTimeout(updateTimer, 500);
    },
    /**
     * Check if cooldown is active
     */
    _isGatewayCooldownActive() {
        const elapsed = Date.now() - lastWhatsAppSendTime;
        return elapsed < WHATSAPP_COOLDOWN_MS;
    },
    onFocusin() {
        super.onFocusin();
        if (this.props.type !== "gateway" && this.thread) {
            this.thread.gateway_notifications = [];
        }
    },
    async onClickFullComposer() {
        if (!this._isWhatsAppGateway()) {
            return super.onClickFullComposer(...arguments);
        }
        const attachmentIds = this.props.composer.attachments.map(
            (attachment) => attachment.id
        );
        const body = this.props.composer.textInputContent;
        const validMentions = this.store.user
            ? this.messageService.getMentionsFromText(body, {
                  mentionedChannels: this.props.composer.mentionedChannels,
                  mentionedPartners: this.props.composer.mentionedPartners,
              })
            : undefined;
        // Debugger
        const context = {
            default_attachment_ids: attachmentIds,
            default_body: await prettifyMessageContent(body, validMentions),
            default_model: this.thread.model,
            default_partner_ids: this.thread.suggestedRecipients
                .filter((recipient) => recipient.checked)
                .map((recipient) => recipient.persona.id),
            default_res_ids: [this.thread.id],
            default_subtype_xmlid: "mail.mt_comment",
            mail_post_autofollow: this.thread.hasWriteAccess,
            default_wizard_partner_ids: Array.from(
                new Set(
                    this.thread.gateway_followers.map((follower) => {
                        return follower.id;
                    })
                )
            ),
            default_wizard_channel_ids: Array.from(
                new Set(
                    this.thread.gateway_followers
                        .map((follower) => {
                            return follower.gateway_channels.map(
                                (channel) => channel?.id
                            );
                        })
                        .flat()
                )
            ),
        };
        const action = {
            name: _t("Gateway message"),
            type: "ir.actions.act_window",
            res_model: "mail.compose.gateway.message",
            view_mode: "form",
            views: [[false, "form"]],
            target: "new",
            context: context,
        };
        const options = {
            onClose: (...args) => {
                // Args === [] : click on 'X'
                // args === { special: true } : click on 'discard'
                const isDiscard = args.length === 0 || args[0]?.special;
                // Otherwise message is posted (args === [undefined])
                if (!isDiscard && this.props.composer.thread.type === "mailbox") {
                    this.notifySendFromMailbox();
                }
                this.clear();
                this.props.messageToReplyTo?.cancel();
                if (this.thread) {
                    this.thread?.fetchNewMessages();
                }
            },
        };
        await this.env.services.action.doAction(action, options);
    },
    /**
     * Check if text is a WhatsApp command and execute it
     * Returns true if command was handled, false otherwise
     */
    async _handleWhatsAppCommand(text) {
        if (!text) return false;
        
        const command = text.trim().toLowerCase();
        
        // Check for /contact or /contacts command
        if (command === "/contact" || command === "/contacts") {
            await this._executeWhatsAppNavigate("contact");
            return true;
        }
        
        // Check for /lead or /crm command
        if (command === "/lead" || command === "/crm") {
            await this._executeWhatsAppNavigate("crm");
            return true;
        }
        
        return false;
    },
    
    /**
     * Execute WhatsApp navigation command
     */
    async _executeWhatsAppNavigate(actionType) {
        try {
            let channelId = null;
            
            // Check if we're in a discuss.channel (WhatsApp channel)
            if (this.thread?.channel_type === "gateway" && this.thread?.id) {
                channelId = this.thread.id;
            }
            // Also check model for discuss.channel
            else if (this.thread?.model === "discuss.channel" && this.thread?.id) {
                channelId = this.thread.id;
            }
            // If we're in res.partner or crm.lead chatter, find the WhatsApp channel
            else if (this.thread?.model === "res.partner" || this.thread?.model === "crm.lead") {
                let partnerId = null;
                
                if (this.thread.model === "res.partner") {
                    partnerId = this.thread.id;
                } else if (this.thread.model === "crm.lead") {
                    // Get partner_id from CRM lead
                    const leadData = await this.env.services.orm.read(
                        "crm.lead",
                        [this.thread.id],
                        ["partner_id"]
                    );
                    if (leadData && leadData[0] && leadData[0].partner_id) {
                        partnerId = leadData[0].partner_id[0];
                    }
                }
                
                if (partnerId) {
                    // Find WhatsApp channel for this partner
                    const gatewayChannels = await this.env.services.orm.searchRead(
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
                        
                        const channels = await this.env.services.orm.searchRead(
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
                            channelId = channels[0].id;
                        }
                    }
                }
            }
            
            if (!channelId) {
                console.warn("[WhatsApp] No channel found for command execution");
                return;
            }
            
            console.log("[WhatsApp] Executing command:", actionType, "channelId:", channelId);
            
            // Call backend to execute the command (with hard refresh)
            await this.env.services.orm.call(
                "discuss.channel",
                "execute_whatsapp_command",
                [[channelId], actionType]
            );
            
            // Clear the composer
            this.clear();
        } catch (error) {
            console.error("[WhatsApp] Command execution error:", error);
        }
    },
    
    /**
     * Override sendMessage to add cooldown for gateway messages and handle commands
     */
    async sendMessage() {
        // Check if this is a WhatsApp gateway (chatter or discuss channel)
        const isGateway = this._isWhatsAppGateway();
        
        console.log("[WhatsApp] sendMessage called, isGateway:", isGateway, "thread:", this.thread?.model, this.thread?.channel_type);
        
        // Check if this is a gateway message and cooldown is active
        if (isGateway && this._isGatewayCooldownActive()) {
            console.log("[WhatsApp] Cooldown active, blocking send");
            // Don't send if cooldown is active
            return;
        }
        
        // Check if this is a WhatsApp command (for gateway composer)
        if (isGateway) {
            // Get text from composer - try multiple sources
            const text = this.props.composer?.textInputContent || 
                        this.props.composer?.text ||
                        this.composer?.text ||
                        "";
            
            console.log("[WhatsApp] Checking command, text:", text);
            
            const isCommand = await this._handleWhatsAppCommand(text);
            if (isCommand) {
                console.log("[WhatsApp] Command handled, not sending as message");
                // Command was handled, don't send as message
                return;
            }
        }
        
        // Call original sendMessage
        await super.sendMessage();
        
        // Start cooldown after sending gateway message
        if (isGateway) {
            console.log("[WhatsApp] Starting cooldown");
            this._startGatewayCooldown();
        }
    },
});
