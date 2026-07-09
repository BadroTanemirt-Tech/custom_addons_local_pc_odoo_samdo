from odoo import models, fields, api, _
from odoo.exceptions import UserError
import re
import logging

_logger = logging.getLogger(__name__)


class CRMLeadPhoneMixin(models.AbstractModel):
    """Mixin for CRM Lead phone selection and contact info filling"""
    _name = 'crm.lead.phone.mixin'
    _description = 'CRM Lead Phone Mixin'

    phone_selection = fields.Char(string='Phone Search', help="Search and select from existing contacts by phone number")
    mobile_country_id = fields.Many2one('res.country', string='Mobile Country', compute='_compute_mobile_country_id', store=True, readonly=False)
    phone_country_id = fields.Many2one('res.country', string='Phone Country', compute='_compute_phone_country_id', store=True, readonly=False)

    @api.depends('phone', 'partner_id')
    def _compute_phone_country_id(self):
        for lead in self:
            phone_to_check = lead.phone
            found_country = False
            if phone_to_check:
                phone_digits = re.sub(r'\D', '', phone_to_check)
                if phone_digits:
                    for length in range(4, 0, -1):
                        if len(phone_digits) >= length:
                            potential_code = phone_digits[:length]
                            try:
                                country = self.env['res.country'].search([('phone_code', '=', int(potential_code))], limit=1)
                                if country:
                                    lead.phone_country_id = country.id
                                    found_country = True
                                    break
                            except ValueError:
                                continue
            if not found_country:
                if lead.partner_id and lead.partner_id.phone_country_id:
                    lead.phone_country_id = lead.partner_id.phone_country_id
                else:
                    lead.phone_country_id = False

    @api.depends('mobile', 'phone', 'partner_id')
    def _compute_mobile_country_id(self):
        for lead in self:
            if lead.partner_id and lead.partner_id.mobile_country_id:
                lead.mobile_country_id = lead.partner_id.mobile_country_id
                continue
            
            phone_to_check = lead.mobile or lead.phone
            if not phone_to_check:
                lead.mobile_country_id = False
                continue

            phone_digits = re.sub(r'\D', '', phone_to_check)
            found_country = False
            if phone_digits:
                for length in range(4, 0, -1):
                    if len(phone_digits) >= length:
                        potential_code = phone_digits[:length]
                        try:
                            country = self.env['res.country'].search([('phone_code', '=', int(potential_code))], limit=1)
                            if country:
                                lead.mobile_country_id = country.id
                                found_country = True
                                break
                        except ValueError:
                            continue
            if not found_country:
                lead.mobile_country_id = False

    @api.onchange('phone_country_id')
    def _onchange_phone_country_update(self):
        if self.phone_country_id and self.phone_country_id.phone_code:
            new_prefix_digits = str(self.phone_country_id.phone_code)
            new_prefix_display = f"+{new_prefix_digits}"
            current_phone = self.phone or ""
            current_phone_digits = re.sub(r'\D', '', current_phone)

            if not current_phone_digits:
                self.phone = f"{new_prefix_display} "
                return

            all_countries = self.env['res.country'].search([('phone_code', '!=', False)])
            sorted_codes = sorted([str(c.phone_code) for c in all_countries], key=len, reverse=True)
            
            national_number_part = current_phone_digits
            for code in sorted_codes:
                if current_phone_digits.startswith(code):
                    national_number_part = current_phone_digits[len(code):]
                    break
            if national_number_part == current_phone_digits:
                national_number_part = current_phone_digits.lstrip('0')
            formatted_phone = f"{new_prefix_display}{national_number_part}" if national_number_part else new_prefix_display
            if self.phone != formatted_phone:
                self.phone = formatted_phone

    @api.onchange('mobile_country_id')
    def _onchange_mobile_country_update(self):
        if self.mobile_country_id and self.mobile_country_id.phone_code:
            new_prefix_digits = str(self.mobile_country_id.phone_code)
            new_prefix_display = f"+{new_prefix_digits}"
            current_mobile = self.mobile or ""
            current_mobile_digits = re.sub(r'\D', '', current_mobile)

            if not current_mobile_digits:
                self.mobile = f"{new_prefix_display} "
                return
            all_countries = self.env['res.country'].search([('phone_code', '!=', False)])
            sorted_codes = sorted([str(c.phone_code) for c in all_countries], key=len, reverse=True)
            
            national_number_part = current_mobile_digits
            for code in sorted_codes:
                if current_mobile_digits.startswith(code):
                    national_number_part = current_mobile_digits[len(code):]
                    break
            if national_number_part == current_mobile_digits:
                national_number_part = current_mobile_digits.lstrip('0')
            formatted_mobile = f"{new_prefix_display}{national_number_part}" if national_number_part else new_prefix_display
            if self.mobile != formatted_mobile:
                self.mobile = formatted_mobile

    @api.onchange('phone')
    def _onchange_phone_set_country(self):
        if self.phone:
            phone_digits = re.sub(r'\D', '', self.phone)
            if not phone_digits:
                return
            for length in range(4, 0, -1):
                if len(phone_digits) >= length:
                    potential_code = phone_digits[:length]
                    try:
                        country = self.env['res.country'].search([('phone_code', '=', int(potential_code))], limit=1)
                        if country:
                            if self.phone_country_id != country:
                                self.phone_country_id = country
                            return
                    except ValueError:
                        continue

    @api.onchange('mobile')
    def _onchange_mobile_set_country(self):
        if self.mobile:
            mobile_digits = re.sub(r'\D', '', self.mobile)
            if not mobile_digits:
                return
            for length in range(4, 0, -1):
                if len(mobile_digits) >= length:
                    potential_code = mobile_digits[:length]
                    try:
                        country = self.env['res.country'].search([('phone_code', '=', int(potential_code))], limit=1)
                        if country:
                            if self.mobile_country_id != country:
                                self.mobile_country_id = country
                            return
                    except ValueError:
                        continue

    @api.onchange('mobile', 'phone')
    def _onchange_mobile_phone_set_country(self):
        self._compute_mobile_country_id()

    @api.onchange('mobile')
    def _onchange_mobile_detect_country(self):
        """Auto-detect country when mobile changes"""
        if self.mobile and not self.mobile_country_id:
            phone_digits = ''.join(c for c in str(self.mobile) if c.isdigit())
            if phone_digits.startswith('00'):
                phone_digits = phone_digits[2:]
            
            if phone_digits:
                for length in [4, 3, 2, 1]:
                    if len(phone_digits) >= length:
                        code = phone_digits[:length]
                        try:
                            country = self.env['res.country'].search([
                                ('phone_code', '=', int(code))
                            ], limit=1)
                            if country:
                                self.mobile_country_id = country.id
                                break
                        except ValueError:
                            pass

    def _clean_phone_number(self, phone_number):
        """Clean phone number for searching"""
        if not phone_number:
            return ''
        cleaned = re.sub(r'[^\d+]', '', phone_number)
        if cleaned.startswith('00'):
            cleaned = '+' + cleaned[2:]
        return cleaned

    def _is_auto_generated_contact_name(self, name):
        """Check if contact name is auto-generated"""
        if not name:
            return True
        return bool(re.match(r'^Customer\s+\d+$', name, re.IGNORECASE))

    @api.onchange('phone_selection')
    def _onchange_phone_selection(self):
        """Handle phone selection"""
        if self.phone_selection:
            self._fill_contact_info_by_phone(self.phone_selection)
            self.phone_selection = False
    
    def _fill_contact_info_by_phone(self, phone_number):
        """Fill contact info based on phone number"""
        if not phone_number:
            return
        partner = self.env['res.partner'].search([
            '|',
            ('phone', '=', phone_number),
            ('mobile', '=', phone_number)
        ], limit=1)
        if partner:
            self.partner_id = partner
            self.phone = partner.phone
            self.mobile = partner.mobile
            if self._is_auto_generated_contact_name(self.partner_name) and partner.name:
                self.partner_name = partner.name
            if not self.email_from and partner.email:
                self.email_from = partner.email
            if not self.street and partner.street:
                self.street = partner.street
            if not self.street2 and partner.street2:
                self.street2 = partner.street2
            if not self.city and partner.city:
                self.city = partner.city
            if not self.state_id and partner.state_id:
                self.state_id = partner.state_id
            if not self.country_id and partner.country_id:
                self.country_id = partner.country_id
            if not self.zip and partner.zip:
                self.zip = partner.zip
            if not self.website and partner.website:
                self.website = partner.website
            if hasattr(partner, 'customer_car_ids') and partner.customer_car_ids and not self.selected_customer_car_id:
                self.selected_customer_car_id = partner.customer_car_ids[0]
        else:
            existing_lead = self.env['crm.lead'].search([
                '|',
                ('phone', '=', phone_number),
                ('mobile', '=', phone_number),
                ('id', '!=', self.id if self.id else 0)
            ], limit=1)
            if existing_lead:
                if self._is_auto_generated_contact_name(self.partner_name) and existing_lead.partner_name:
                    self.partner_name = existing_lead.partner_name
                if not self.email_from and existing_lead.email_from:
                    self.email_from = existing_lead.email_from
                self.phone = phone_number
                self.mobile = phone_number
            else:
                self.mobile = phone_number

    @api.model
    def get_phone_suggestions(self, search_term):
        """Get phone number suggestions from partners and leads"""
        if not search_term or len(search_term) < 2:
            return []
        try:
            clean_term = self._clean_phone_number(search_term)
            domain = [
                '|', '|', '|',
                ('phone', 'ilike', search_term),
                ('mobile', 'ilike', search_term),
                ('phone', 'ilike', clean_term),
                ('mobile', 'ilike', clean_term)
            ]
            partners = self.env['res.partner'].search(domain, limit=10)
            results = []
            seen_phones = set()            
            for partner in partners:
                phones = [partner.phone, partner.mobile]
                for phone in phones:
                    if phone and phone not in seen_phones:
                        customer_cars = []
                        if hasattr(partner, 'customer_car_ids'):
                            for car in partner.customer_car_ids:
                                customer_cars.append({
                                    'id': car.id,
                                    'name': car.name_get()[0][1] if car.name_get() else car.name,
                                    'brand': car.brand_id.name if car.brand_id else '',
                                    'model': car.model_id.name if car.model_id else '',
                                    'year': car.year or '',
                                    'vin': car.vin or '',
                                })
                        results.append({
                            'label': f"{phone} - {partner.name}",
                            'value': phone,
                            'phone': phone,
                            'name': partner.name,
                            'email': partner.email or '',
                            'partner_id': partner.id,
                            'street': partner.street or '',
                            'street2': partner.street2 or '',
                            'city': partner.city or '',
                            'state_id': partner.state_id.id if partner.state_id else False,
                            'country_id': partner.country_id.id if partner.country_id else False,
                            'zip': partner.zip or '',
                            'website': partner.website or '',
                            'is_company': partner.is_company,
                            'customer_cars': customer_cars,
                            'type': 'customer' if partner.is_company else 'contact'
                        })
                        seen_phones.add(phone)
            if len(results) < 10:
                lead_domain = [
                    '|',
                    ('phone', 'ilike', search_term),
                    ('phone', 'ilike', clean_term),
                    ('id', '!=', self.id if self.id else 0)
                ]
                recent_leads = self.env['crm.lead'].search(
                    lead_domain, 
                    limit=10 - len(results),
                    order='create_date desc'
                )
                for lead in recent_leads:
                    if lead.phone and lead.phone not in seen_phones:
                        display_name = lead.partner_name or lead.name or 'Unknown'
                        results.append({
                            'label': f"{lead.phone} - {display_name}",
                            'value': lead.phone,
                            'phone': lead.phone,
                            'name': display_name,
                            'email': lead.email_from or '',
                            'partner_id': lead.partner_id.id if lead.partner_id else False,
                            'street': lead.street or '',
                            'street2': lead.street2 or '',
                            'city': lead.city or '',
                            'state_id': lead.state_id.id if lead.state_id else False,
                            'country_id': lead.country_id.id if lead.country_id else False,
                            'zip': lead.zip or '',
                            'website': lead.website or '',
                            'is_company': False,
                            'customer_cars': [],
                            'type': 'lead'
                        })
                        seen_phones.add(lead.phone)
            return results
        except Exception as e:
            _logger.error(f"Error in get_phone_suggestions: {str(e)}")
            return []

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        """When partner changes, update phone and car info"""
        if self.partner_id:
            self.phone = self.partner_id.phone
            self.mobile = self.partner_id.mobile
            if self.partner_id.customer_car_ids:
                self.selected_customer_car_id = self.partner_id.customer_car_ids[0].id
            else:
                self.selected_customer_car_id = False
        else:
            self.selected_customer_car_id = False

    @api.onchange('phone')
    def _onchange_phone_search_partner(self):
        """When phone changes, search for matching partner"""
        if self.phone and not self.partner_id:
            self._fill_contact_info_by_phone(self.phone)

    @api.onchange('mobile')
    def _onchange_mobile_search_partner(self):
        """When mobile changes, search for matching partner"""
        if self.mobile and not self.partner_id:
            partner = self.env['res.partner'].search([
                ('mobile', '=', self.mobile)
            ], limit=1)
            if partner:
                self.partner_id = partner
                if self._is_auto_generated_contact_name(self.partner_name) and partner.name:
                    self.partner_name = partner.name
                if not self.email_from and partner.email:
                    self.email_from = partner.email
                if hasattr(partner, 'customer_car_ids') and partner.customer_car_ids and not self.selected_customer_car_id:
                    self.selected_customer_car_id = partner.customer_car_ids[0]

    def action_view_customer_cars(self):
        """Open customer cars view"""
        self.ensure_one()
        if not self.partner_id:
            return
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cars of %s') % self.partner_id.name,
            'res_model': 'customer.car',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.partner_id.id)],
            'context': {'default_partner_id': self.partner_id.id},
            'target': 'new',
        }
