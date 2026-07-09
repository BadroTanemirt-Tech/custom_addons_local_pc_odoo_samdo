import { markup, Component } from "@odoo/owl";
import { UserMenu } from "@web/webclient/user_menu/user_menu";
import { patch } from "@web/core/utils/patch";
import { session } from "@web/session";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

patch(UserMenu.prototype, {
    setup() {
        super.setup(...arguments);
        this.dialogService = useService("dialog");
        this.customVersion = session.custom_version || '0.0.0';
        this.customChangelog = session.custom_changelog || '';
        
        // Show popup if version info is available and not yet seen
        if (session.show_version_popup && session.version_informations) {
            setTimeout(() => {
                this.showVersionPopup();
            }, 1000);
        }
    },

    async showVersionPopup() {
        const title = "New Version Released: " + session.custom_version;
        
        this.dialogService.add(VersionPopup, {
            title: title,
            content: markup(session.version_informations),
           
            confirm: async () => {
                await rpc("/web/dataset/call_kw/custom.version.history/mark_version_as_seen", {
                    model: 'custom.version.history',
                    method: 'mark_version_as_seen',
                    args: [],
                    kwargs: {},
                });
            }
        });
    },

    showVersionPopupManual() {
        if (session.version_informations) {
            this.showVersionPopup();
        }
    }
});

import { Dialog } from "@web/core/dialog/dialog";

class VersionPopup extends Component {
    static template = "custom_version_controller.VersionPopup";
    static components = { Dialog };
    static props = ["title", "content", "confirm", "close"];

    async onConfirm() {
        if (this.props.confirm) {
            await this.props.confirm();
        }
        this.props.close();
    }
}
