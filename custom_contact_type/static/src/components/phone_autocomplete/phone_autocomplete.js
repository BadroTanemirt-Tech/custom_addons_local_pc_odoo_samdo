import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { useDebounced } from "@web/core/utils/timing";

const { Component, useState, onWillUpdateProps, onWillDestroy, useRef } = owl;

export class PhoneAutocomplete extends Component {
    static template = "custom_contact_type.PhoneAutocomplete";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.inputRef = useRef("inputRef");
        this.state = useState({
            suggestions: [],
            showSuggestions: false,
            isLoading: false,
            hasError: false,
            selectedIndex: -1,
            currentValue: this.props.value || '',
        });
        this.selectionMade = false;
        this.debouncedSearch = useDebounced(this.performSearch.bind(this), 400);

        onWillUpdateProps((nextProps) => {
            if (this.props.value !== nextProps.value) {
                this.state.currentValue = nextProps.value || '';
            }
        });

        onWillDestroy(() => {
            this.debouncedSearch.cancel();
        });
    }

    async performSearch(searchTerm) {
        if (!searchTerm || searchTerm.length < 3) {
            this.state.suggestions = [];
            this.state.showSuggestions = false;
            this.state.isLoading = false;
            return;
        }

        this.state.isLoading = true;
        this.state.hasError = false;

        try {
            const suggestions = await this.orm.call(
                "crm.lead",
                "get_phone_suggestions",
                [searchTerm]
            );
            
            if (this.state.currentValue === searchTerm) {
                this.state.suggestions = suggestions;
                this.state.showSuggestions = suggestions.length > 0;
                this.state.selectedIndex = -1;
            }
        } catch (error) {
            console.error("Error fetching phone suggestions:", error);
            this.state.hasError = true;
            this.notification.add("Error searching phone numbers", { type: "danger" });
        } finally {
            if (this.state.currentValue === searchTerm) {
                this.state.isLoading = false;
            }
        }
    }

    onInput(ev) {
        const inputValue = ev.target.value;
        this.state.currentValue = inputValue;
        this.selectionMade = false;
        this.state.hasError = false;
        this.state.selectedIndex = -1;

        this.props.record.update({ [this.props.name]: inputValue });

        this.debouncedSearch(inputValue);
    }

    onKeyDown(ev) {
        if (!this.state.showSuggestions || this.state.suggestions.length === 0) return;

        switch (ev.key) {
            case 'ArrowDown':
                ev.preventDefault();
                this.state.selectedIndex = (this.state.selectedIndex + 1) % this.state.suggestions.length;
                break;
            case 'ArrowUp':
                ev.preventDefault();
                this.state.selectedIndex = (this.state.selectedIndex - 1 + this.state.suggestions.length) % this.state.suggestions.length;
                break;
            case 'Enter':
                ev.preventDefault();
                if (this.state.selectedIndex !== -1) {
                    this.onSelect(this.state.suggestions[this.state.selectedIndex]);
                }
                break;
            case 'Escape':
                this.state.showSuggestions = false;
                this.state.selectedIndex = -1;
                break;
        }
    }

    async onSelect(suggestion) {
        this.selectionMade = true;
        this.state.showSuggestions = false;
        this.state.currentValue = suggestion.phone || suggestion.value;

        const updateData = {
            [this.props.name]: this.state.currentValue,
        };

        if (this.props.record.fields.partner_id && suggestion.partner_id) {
            updateData.partner_id = [suggestion.partner_id, suggestion.name];
        }

        const currentRecord = this.props.record.data;
        const availableFields = this.props.record.fields;

        const simpleFieldsMap = {
            partner_name: suggestion.name,
            email_from: suggestion.email,
            street: suggestion.street,
            street2: suggestion.street2,
            city: suggestion.city,
            zip: suggestion.zip,
            website: suggestion.website,
        };

        for (const [field, value] of Object.entries(simpleFieldsMap)) {
            if (availableFields[field] && (!currentRecord[field] || currentRecord[field] === '') && value) {
                updateData[field] = value;
            }
        }

        if (availableFields.state_id && !currentRecord.state_id && suggestion.state_id) {
            updateData.state_id = suggestion.state_id;
        }
        if (availableFields.country_id && !currentRecord.country_id && suggestion.country_id) {
            updateData.country_id = suggestion.country_id;
        }

        if (availableFields.selected_customer_car_id && suggestion.customer_cars?.length > 0 && !currentRecord.selected_customer_car_id) {
            const firstCar = suggestion.customer_cars[0];
            updateData.selected_customer_car_id = [firstCar.id, firstCar.name];
        }

        await this.props.record.update(updateData);
        this.notification.add(`Customer information loaded: ${suggestion.name}`, { 
            type: "success",
            title: "Auto-fill Complete"
        });
    }

    onBlur() {
        setTimeout(() => {
            this.state.showSuggestions = false;
        }, 200);
    }

    onFocus() {
        if (this.state.currentValue && this.state.suggestions.length > 0) {
            this.state.showSuggestions = true;
        }
    }
}

registry.category("fields").add("phone_autocomplete", {
    component: PhoneAutocomplete,
    supportedTypes: ["char"],
});