import {Message} from "@mail/core/common/message";
import {_t} from "@web/core/l10n/translation";
import {patch} from "@web/core/utils/patch";

patch(Message.prototype, {
    hasAuthorClickable() {
        // Make WhatsApp message authors clickable if they have an id
        if (this.message.gateway_type === "whatsapp" && this.message.author?.id) {
            return true;
        }
        if (
            this.message.gateway_type &&
            this.message.author?.type === "guest" &&
            this.message.author.id
        ) {
            return true;
        }
        return super.hasAuthorClickable();
    },
    getAuthorText() {
        // For WhatsApp messages with partner author, show "Open Contact/CRM"
        if (this.message.gateway_type === "whatsapp" && this.message.author?.id) {
            // Check if author is a partner (not a guest)
            if (this.message.author.type !== "guest") {
                return _t("Open Contact or CRM");
            }
        }
        if (this.hasAuthorClickable() && this.message.gateway_type) {
            return _t("Create partner");
        }
        return super.getAuthorText();
    },
    async onClickAuthor(ev) {
        console.log("[WhatsApp] onClickAuthor called", {
            gateway_type: this.message.gateway_type,
            author: this.message.author,
            author_type: this.message.author?.type,
            author_id: this.message.author?.id,
            author_userId: this.message.author?.userId,
        });
        
        // For WhatsApp messages, check if author is a partner (linked to contact)
        if (this.message.gateway_type === "whatsapp" && this.message.author?.id) {
            const isGuest = this.message.author.type === "guest";
            
            // If not a guest, it's likely a partner
            if (!isGuest) {
                ev.stopPropagation();
                ev.preventDefault();
                
                // Get partner ID - try multiple methods
                let partnerId = null;
                
                // Method 1: Direct ID if type is partner
                if (this.message.author.type === "partner") {
                    partnerId = this.message.author.id;
                }
                // Method 2: Try to get from userId
                else if (this.message.author.userId) {
                    // userId might be the partner ID or we need to fetch it
                    try {
                        const user = await this.env.services.orm.read(
                            "res.users",
                            [this.message.author.userId],
                            ["partner_id"]
                        );
                        if (user && user[0] && user[0].partner_id) {
                            partnerId = user[0].partner_id[0];
                        }
                    } catch (e) {
                        console.error("[WhatsApp] Error fetching user:", e);
                    }
                }
                // Method 3: Use author.id directly (might be partner ID)
                if (!partnerId && this.message.author.id) {
                    partnerId = this.message.author.id;
                }
                
                if (partnerId) {
                    console.log("[WhatsApp] Opening navigation wizard for partner:", partnerId);
                    // Show navigation wizard to choose between Contact and CRM
                    return this.env.services.action.doAction({
                        name: _t("Navigate to"),
                        type: "ir.actions.act_window",
                        res_model: "whatsapp.navigation.wizard",
                        context: {
                            default_partner_id: partnerId,
                        },
                        views: [[false, "form"]],
                        target: "new",
                    });
                }
            }
        }
        
        // For other gateway types or guests, use original behavior
        if (this.message.gateway_type && this.hasAuthorClickable()) {
            ev.stopPropagation();
            return this.env.services.action.doAction({
                name: _t("Manage guest"),
                type: "ir.actions.act_window",
                res_model: "mail.guest.manage",
                context: {default_guest_id: this.message.author.id},
                views: [[false, "form"]],
                target: "new",
            });
        }
        return super.onClickAuthor(...arguments);
    },
    onClickLinkGatewayToThread() {
        this.env.services.action.doAction({
            name: _t("Link Message to thread"),
            type: "ir.actions.act_window",
            res_model: "mail.message.gateway.link",
            context: {default_message_id: this.message.id},
            views: [[false, "form"]],
            target: "new",
        });
    },
    onClickSendWithGateway() {
        this.env.services.action.doAction({
            name: _t("Send with gateway"),
            type: "ir.actions.act_window",
            res_model: "mail.message.gateway.send",
            context: {
                ...this.props.message.gateway_channel_data,
                default_message_id: this.props.message.id,
            },
            views: [[false, "form"]],
            target: "new",
        });
    },
    openGatewayThreadRecord() {
        this.store.env.services.action.doAction({
            type: "ir.actions.act_window",
            res_id: this.message.gateway_thread_data.id,
            res_model: this.message.gateway_thread_data.model,
            views: [[false, "form"]],
        });
    },
});
