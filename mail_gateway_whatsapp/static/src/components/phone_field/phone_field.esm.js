import {PhoneField} from "@web/views/fields/phone/phone_field";
import {SendWhatsappButton} from "../send_whatsapp_button/send_whatsapp_button.esm";
import {patch} from "@web/core/utils/patch";

patch(PhoneField, {
    components: {
        ...PhoneField.components,
        SendWhatsappButton,
    },
    defaultProps: {
        ...PhoneField.defaultProps,
        enableButton: true,
    },
    props: {
        ...PhoneField.props,
        enableButton: {type: Boolean, optional: true},
    },
    extractProps: ({attrs}) => {
        // Enable WhatsApp button by default, unless explicitly disabled
        const enableButton = attrs.options?.enable_sms === false ? false : true;
        return {
            enableButton: enableButton,
            placeholder: attrs.placeholder,
        };
    },
});
