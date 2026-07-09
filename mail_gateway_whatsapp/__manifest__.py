# Copyright 2022 Creu Blanca
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

{
    "name": "Mail Whatsapp Gateway",
    "summary": """
        Set a gateway for whatsapp""",
    "version": "18.0.1.0.0",
    "license": "AGPL-3",
    "author": "Creu Blanca, Dixmit, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/social",
    "depends": ["mail_gateway", "phone_validation", "crm"],
    "external_dependencies": {"python": ["requests_toolbelt"]},
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "wizards/whatsapp_composer.xml",
        "wizards/mail_compose_gateway_message.xml",
        "wizards/whatsapp_channel_delete.xml",
        "wizards/whatsapp_navigation_wizard.xml",
        "views/mail_whatsapp_template_views.xml",
        "views/mail_gateway.xml",
        "views/mail_whatsapp_discuss_app.xml",
        "views/mail_whatsapp_discuss_templates.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "mail_gateway_whatsapp/static/src/core/common/suggestion_hook_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/common/suggestion_service_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/common/composer_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/common/composer_patch.xml",
            "mail_gateway_whatsapp/static/src/core/web/hard_reload_client_action.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/**/*",
            "mail_gateway_whatsapp/static/src/core/web/index.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/messaging_menu_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/chat_hub_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/channel_member_list_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/discuss_client_action_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/whatsapp_thread_actions.esm.js",
            "mail_gateway_whatsapp/static/src/discuss/core/web/thread_actions_patch.esm.js",
            "mail_gateway_whatsapp/static/src/views/partner_form_patch.esm.js",
            "mail_gateway_whatsapp/static/src/core/web/whatsapp_discuss_app.scss",
            "mail_gateway_whatsapp/static/src/core/web/whatsapp_discuss_app.xml",
            "mail_gateway_whatsapp/static/src/components/**/*",
            "mail_gateway_whatsapp/static/src/components/chat_window/chat_window_patch.xml",
        ],
    },
}
