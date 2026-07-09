from odoo import models, fields, api, _
import re
from odoo.exceptions import ValidationError, UserError
from odoo.osv import expression
import logging
from odoo.tools import file_path
import os
import base64
from datetime import timedelta

_logger = logging.getLogger(__name__)

class ResPartner(models.Model):
    _inherit = 'res.partner'
    
    phone_country_id = fields.Many2one('res.country',string='Phone Country Code',readonly=True,help="Country for phone number formatting and code")
    mobile_country_id = fields.Many2one('res.country',string='Mobile Country Code',readonly=True,help="Country for mobile number formatting and code")
    mobile = fields.Char(string='Main Mobile', index=True, help="Mobile phone number", required=True)
    partner_custom_type = fields.Selection(
        selection=[
            ('person', 'Personal'),
            ('garage', 'Garage'),
            ('whole_sales', 'Shop'),
            ('freelancer', 'Freelancer'),
            ('company', 'Company(B2B)'),
            ('wholesales', 'Wholesales (EXPORT)')
        ],
        string='Contact Type',
        default='person',
        required=True,
        tracking=True
    )
    is_company = fields.Boolean(string='Is a Company',compute='_compute_company_type_fields',store=True,readonly=True)
    company_type = fields.Selection(selection=[('person', 'Personal'), ('company', 'Company(B2B)')],compute='_compute_company_type_fields',store=True,readonly=True)
    customer_car_ids = fields.One2many('customer.car','partner_id',string='Customer Cars')
    contact_source = fields.Many2one('contact.source',string='Source',tracking=True,required=True,help="How this contact was acquired.")
    car_count = fields.Integer(compute='_compute_car_count', string='Car Count')
    global_search = fields.Char(string="Global Search",search='_search_global',store=False)
    date_from = fields.Date(string="Date From",search='_search_date_from',store=False)
    date_to = fields.Date(string="Date To",search='_search_date_to',store=False)
    car_vins = fields.Char(string='Car VINs',compute='_compute_car_vins',search='_search_car_vins',store=False)
    car_brand_search = fields.Char(string='Car Brand', search='_search_car_brand', store=False)
    car_model_search = fields.Char(string='Car Model', search='_search_car_model', store=False)
    car_year_search = fields.Char(string='Car Year', search='_search_car_year', store=False)
    first_car_brand_name = fields.Char(string="First Car Brand",compute='_compute_first_car_details')
    first_car_model_name = fields.Char(string="First Car Model",compute='_compute_first_car_details')
    first_car_brand_logo = fields.Binary(string="First Car Brand Logo",compute='_compute_first_car_details')
    contact_person_name = fields.Char(string='Contact Personal', tracking=True)
    trn = fields.Char(string='TRN (Tax Registration Number)',tracking=True,help='Tax Registration Number')    
    trade_license_copy = fields.Binary(string='Trade License Copy')
    trade_license_name = fields.Char(string='Trade License Filename', tracking=True)
    vat_certificate = fields.Binary(string='VAT Certificate (TRN Document)')
    vat_certificate_name = fields.Char(string='VAT Certificate Filename', tracking=True)
    
    trade_license_url = fields.Char(compute='_compute_document_urls')
    vat_certificate_url = fields.Char(compute='_compute_document_urls')


    def _compute_document_urls(self):
        for partner in self:
            base_url = "/web/content/res.partner/%s/" % partner.id
            partner.trade_license_url = base_url + "trade_license_copy?download=false" if partner.trade_license_copy else False
            partner.vat_certificate_url = base_url + "vat_certificate?download=false" if partner.vat_certificate else False

    def action_view_trade_license(self):
        self.ensure_one()
        if self.trade_license_url:
            return {
                'type': 'ir.actions.act_url',
                'url': self.trade_license_url,
                'target': 'new',
            }

    def action_view_vat_certificate(self):
        self.ensure_one()
        if self.vat_certificate_url:
            return {
                'type': 'ir.actions.act_url',
                'url': self.vat_certificate_url,
                'target': 'new',
            }
        
    custom_country = fields.Many2one('res.country',tracking=True)
    custom_state =  fields.Many2one('res.country.state',tracking=True)
    custom_city = fields.Char(store=True,tracking=True)
    custom_street = fields.Char(store=True,tracking=True)

    @api.constrains('phone')
    def _check_unique_phone(self):
        for partner in self:
            if partner.phone and partner.phone.strip() == '+':
                continue
            
            if partner.user_ids:
                continue

            if partner.phone:
                domain = [('phone', '=', partner.phone), ('id', '!=', partner.id)]
                existing_partner = self.search(domain, limit=1)
                if existing_partner:
                    raise ValidationError(
                        _("The phone number '%(phone)s' is already assigned to the contact '%(partner_name)s'.",
                          phone=partner.phone,
                          partner_name=existing_partner.name)
                    )

    @api.constrains('mobile')
    def _check_unique_mobile(self):
        for partner in self:
            if partner.mobile and partner.mobile.strip() == '+':
                continue

            if partner.user_ids:
                continue

            if partner.mobile:
                domain = [('mobile', '=', partner.mobile), ('id', '!=', partner.id)]
                existing_partner = self.search(domain, limit=1)
                if existing_partner:
                    raise ValidationError(
                        _("The mobile number '%(mobile)s' is already assigned to the contact '%(partner_name)s'.",
                          mobile=partner.mobile,
                          partner_name=existing_partner.name)
                    )
  
    #@api.constrains('trn')
    #def _check_unique_trn(self):
     #   for partner in self:
      #      if partner.trn:
       #         trn_val = partner.trn.strip()
        #        if not trn_val:
         #           continue
          #      
           #     if not re.fullmatch(r'\d{15}', trn_val):
            #        raise ValidationError(
             #           _("TRN must be exactly 15 digits.")
              #      )                
#
 #               domain = [('trn', '=', trn_val), ('id', '!=', partner.id)]
  #              existing_partner = self.search(domain, limit=1)
   #             if existing_partner:
    #                raise ValidationError(
     #                   _("The TRN '%(trn)s' is already assigned to the contact '%(partner_name)s'. TRN must be unique.",
      #                    trn=trn_val,
       #                   partner_name=existing_partner.name)
        #            )

    @api.model
    def _get_next_customer_number(self):
        last_partner = self.search([
            ('name', 'ilike', 'Customer %')
        ], order='id desc', limit=1)
        if last_partner:
            try:
                last_name = last_partner.name
                upper_name = last_name.upper()
                if 'CUSTOMER ' in upper_name:
                    number_part = upper_name.replace('CUSTOMER ', '')
                    last_number = int(number_part.strip())
                    next_number = last_number + 1
                else:
                    next_number = 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1
        return f"CUSTOMER {next_number:02d}"

    @api.model
    def _get_next_customer_email(self):
        last_partner = self.search([
            ('email', 'like', 'Client%@Samdo.ae')
        ], order='id desc', limit=1)
        if last_partner:
            try:
                last_email = last_partner.email
                if 'Client' in last_email and '@Samdo.ae' in last_email:
                    number_part = last_email.replace('Client', '').replace('@Samdo.ae', '')
                    last_number = int(number_part)
                    next_number = last_number + 1
                else:
                    next_number = 1
            except (ValueError, AttributeError):
                next_number = 1
        else:
            next_number = 1
        return f"Client{next_number}@Samdo.ae"

    @api.model
    def default_get(self, fields_list):
        defaults = super(ResPartner, self).default_get(fields_list)
        ctx = self.env.context
        is_user_creation = (
            ctx.get('active_model') == 'res.users' or 
            ctx.get('params', {}).get('model') == 'res.users'
        )
        if 'name' in fields_list and not defaults.get('name') and not is_user_creation:
            defaults['name'] = self._get_next_customer_number()
        
        if 'email' in fields_list and not defaults.get('email') and not is_user_creation:
            defaults['email'] = self._get_next_customer_email()
            
        if 'mobile' in fields_list and not defaults.get('mobile'):
            defaults['mobile'] = '+'
        
        if 'contact_source' in fields_list and not defaults.get('contact_source'):
            # Get or create a default contact source "Unknown" if none exists
            default_source = self.env['contact.source'].search([('active', '=', True)], limit=1)
            if not default_source:
                # Create a default source if none exists
                default_source = self.env['contact.source'].create({
                    'name': 'Unknown',
                    'active': True
                })
            defaults['contact_source'] = default_source.id
        
        #if 'phone' in fields_list and not defaults.get('phone'):
         #   defaults['phone'] = '+'        
        return defaults
    
    @api.depends('partner_custom_type')
    def _compute_company_type_fields(self):
        """Computes is_company and company_type for database storage."""
        for partner in self:
            if partner.partner_custom_type in ['company', 'garage', 'whole_sales', 'wholesales']:
                partner.is_company = True
                partner.company_type = 'company'
            else:
                partner.is_company = False
                partner.company_type = 'person'

    @api.onchange('partner_custom_type')
    def _onchange_partner_custom_type(self):
        """Updates the UI fields instantly when partner_custom_type changes."""
        if self.partner_custom_type in ['company', 'garage', 'whole_sales', 'wholesales']:
            self.is_company = True
            self.company_type = 'company'
        else:
            self.is_company = False
            self.company_type = 'person'

    @api.depends('customer_car_ids')
    def _compute_car_count(self):
        for partner in self:
            partner.car_count = len(partner.customer_car_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_duplicate_vin_warning(vals)

        types_to_update = ['person', 'company', 'garage', 'whole_sales', 'freelancer', 'wholesales']
        for vals in vals_list:
            if vals.get('partner_custom_type') in types_to_update and not vals.get('image_1920'):
                try:
                    image_path = file_path(f"custom_contact_type/static/img/{vals.get('partner_custom_type')}.png")
                    if image_path:
                        with open(image_path, 'rb') as f:
                            vals['image_1920'] = base64.b64encode(f.read())
                except (IOError, OSError, FileNotFoundError):
                    pass

        if not isinstance(vals_list, list):
            vals_list = [vals_list]
            
        for vals in vals_list:
            if not vals.get('name'):
                vals['name'] = self._get_next_customer_number()
            
            # Capitalize name and contact_person_name
            if isinstance(vals.get('name'), str):
                vals['name'] = vals['name'].upper()
            if isinstance(vals.get('contact_person_name'), str):
                vals['contact_person_name'] = vals['contact_person_name'].upper()

            if not vals.get('email'):
                vals['email'] = self._get_next_customer_email()
        return super(ResPartner, self).create(vals_list)

    def _check_duplicate_vin_warning(self, vals):
        """
        Checks for duplicate VIN in the provided vals and raises a warning if found.
        """
        pass

    def write(self, vals):
        # Capitalize name and contact_person_name
        if isinstance(vals.get('name'), str):
            vals['name'] = vals['name'].upper()
        if isinstance(vals.get('contact_person_name'), str):
            vals['contact_person_name'] = vals['contact_person_name'].upper()

        # Ensure country fields are preserved if they're not in vals (but only if phone/mobile is not being deleted)
        for partner in self:
            # Check if phone is being deleted
            phone_value = vals.get('phone', None)
            is_phone_being_deleted = 'phone' in vals and (phone_value is False or phone_value == '' or phone_value is None or (isinstance(phone_value, str) and not phone_value.strip()))
            
            # Check if mobile is being deleted
            mobile_value = vals.get('mobile', None)
            is_mobile_being_deleted = 'mobile' in vals and (mobile_value is False or mobile_value == '' or mobile_value is None or (isinstance(mobile_value, str) and not mobile_value.strip()))
            
            # Preserve country fields only if phone/mobile is not being deleted
            if 'phone' in vals and 'phone_country_id' not in vals and not is_phone_being_deleted and partner.phone_country_id:
                vals['phone_country_id'] = partner.phone_country_id.id
            elif is_phone_being_deleted:
                # Clear phone_country_id when phone is deleted
                vals['phone_country_id'] = False
            
            if 'mobile' in vals and 'mobile_country_id' not in vals and not is_mobile_being_deleted and partner.mobile_country_id:
                vals['mobile_country_id'] = partner.mobile_country_id.id
            elif is_mobile_being_deleted:
                # Clear mobile_country_id when mobile is deleted
                vals['mobile_country_id'] = False
        
        self._update_phone_with_country_code(vals)
        self._update_mobile_with_country_code(vals)
        
        # Track if name changed for gateway channel update
        name_changed = 'name' in vals
        
        # After updating, ensure country fields are set if detected from phone numbers
        for partner in self:
            phone_value = vals.get('phone', partner.phone)
            # Ensure phone_value is a string before processing
            if 'phone' in vals and phone_value and isinstance(phone_value, str) and phone_value.strip() and not vals.get('phone_country_id'):
                # Try to detect country from phone number if not set
                phone_digits = re.sub(r'\D', '', phone_value)
                if phone_digits:
                    for length in range(4, 0, -1):
                        if len(phone_digits) >= length:
                            potential_code = phone_digits[:length]
                            try:
                                country = self.env['res.country'].search(
                                    [('phone_code', '=', int(potential_code))], limit=1
                                )
                                if country:
                                    vals['phone_country_id'] = country.id
                                    break
                            except ValueError:
                                continue
            
            mobile_value = vals.get('mobile', partner.mobile)
            # Ensure mobile_value is a string before processing
            if 'mobile' in vals and mobile_value and isinstance(mobile_value, str) and mobile_value.strip() and not vals.get('mobile_country_id'):
                # Try to detect country from mobile number if not set
                mobile_digits = re.sub(r'\D', '', mobile_value)
                if mobile_digits:
                    for length in range(4, 0, -1):
                        if len(mobile_digits) >= length:
                            potential_code = mobile_digits[:length]
                            try:
                                country = self.env['res.country'].search(
                                    [('phone_code', '=', int(potential_code))], limit=1
                                )
                                if country:
                                    vals['mobile_country_id'] = country.id
                                    break
                            except ValueError:
                                continue
        
        # Track if name changed for gateway channel update
        name_changed = 'name' in vals
        
        # Update gateway channels if name changed
        result = super(ResPartner, self).write(vals)
        if name_changed:
            self._update_gateway_channels_name()
        
        return result
    
    def _update_gateway_channels_name(self):
        """Update gateway channel names when partner name changes"""
        for partner in self:
            # Find all gateway channels where this partner is a member (excluding current user)
            gateway_channels = self.env['discuss.channel'].search([
                ('channel_type', '=', 'gateway'),
                ('channel_member_ids.partner_id', '=', partner.id)
            ])
            
            # Update channel name to match partner's new name
            new_name = partner.name or partner.display_name
            for channel in gateway_channels:
                # Check if this channel is linked to this partner
                # (i.e., partner is a member and not the current user)
                partner_member = channel.channel_member_ids.filtered(
                    lambda m: m.partner_id == partner and m.partner_id != self.env.user.partner_id
                )[:1]
                if partner_member:
                    # Update channel name
                    channel.write({'name': new_name})
                    # Broadcast update to store so frontend updates
                    # Use _broadcast to notify all channel members
                    channel._broadcast(channel.channel_member_ids.partner_id.ids)

    def _update_phone_with_country_code(self, vals):
        for partner in self:
            phone_val = vals.get('phone', partner.phone)
            country_id_val = vals.get('phone_country_id', partner.phone_country_id.id if partner.phone_country_id else False)
            
            if country_id_val and phone_val is not None and isinstance(phone_val, str) and phone_val.strip():
                country = self.env['res.country'].browse(country_id_val)
                if country.exists() and country.phone_code:
                    prefix = f"+{country.phone_code}"
                    phone_val_stripped = phone_val.strip()
                    if not phone_val_stripped.startswith(prefix):
                        national_number = re.sub(r'^\+?\d*\s*', '', phone_val_stripped).strip()
                        national_number_clean = re.sub(r'\s+', '', national_number)
                        vals['phone'] = f"{prefix}{national_number_clean}" if national_number_clean else prefix
                    else:
                        vals['phone'] = re.sub(r'\s+', '', phone_val_stripped)
            elif country_id_val and (phone_val is None or phone_val == False or (isinstance(phone_val, str) and not phone_val.strip())) and 'phone' not in vals and not partner.phone:
                country = self.env['res.country'].browse(country_id_val)
                if country.exists() and country.phone_code:
                    vals['phone'] = f"+{country.phone_code} "
            elif 'phone' in vals and (phone_val is False or phone_val == '' or phone_val is None):
                if not phone_val:
                    vals['phone'] = False

    def _update_mobile_with_country_code(self, vals):
        for partner in self:
            mobile_val = vals.get('mobile', partner.mobile)
            country_id_val = vals.get('mobile_country_id', partner.mobile_country_id.id if partner.mobile_country_id else False)
            
            if country_id_val and mobile_val is not None and isinstance(mobile_val, str) and mobile_val.strip():
                country = self.env['res.country'].browse(country_id_val)
                if country.exists() and country.phone_code:
                    prefix = f"+{country.phone_code}"
                    mobile_val_stripped = mobile_val.strip()
                    if not mobile_val_stripped.startswith(prefix):
                        national_number = re.sub(r'^\+?\d*\s*', '', mobile_val_stripped).strip()
                        national_number_clean = re.sub(r'\s+', '', national_number)
                        vals['mobile'] = f"{prefix}{national_number_clean}" if national_number_clean else prefix
                    else:
                        vals['mobile'] = re.sub(r'\s+', '', mobile_val_stripped)
            elif country_id_val and (mobile_val is None or mobile_val == False or (isinstance(mobile_val, str) and not mobile_val.strip())) and 'mobile' not in vals and not partner.mobile:
                country = self.env['res.country'].browse(country_id_val)
                if country.exists() and country.phone_code:
                    vals['mobile'] = f"+{country.phone_code} "
            elif 'mobile' in vals and (mobile_val is False or mobile_val == '' or mobile_val is None):
                if not mobile_val:
                    vals['mobile'] = False

    @api.onchange('phone_country_id')
    def _onchange_phone_country_update(self):
        """
        Formats the phone number based on the selected country, preserving the national number.
        """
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
        """
        Formats the mobile number based on the selected country, preserving the national number.
        """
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
        """
        Detects the country from the phone number and sets the country field.
        """
        if self.phone:
            phone_digits = re.sub(r'\D', '', self.phone)
            if not phone_digits:
                return
            for length in range(4, 0, -1):
                if len(phone_digits) >= length:
                    potential_code = phone_digits[:length]
                    try:
                        country = self.env['res.country'].search(
                            [('phone_code', '=', int(potential_code))], limit=1
                        )
                        if country:
                            if self.phone_country_id != country:
                                self.phone_country_id = country
                            return
                    except ValueError:
                        continue

    @api.onchange('mobile')
    def _onchange_mobile_set_country(self):
        """
        Detects the country from the mobile number and sets the country field.
        """
        if self.mobile:
            mobile_digits = re.sub(r'\D', '', self.mobile)
            if not mobile_digits:
                return
            for length in range(4, 0, -1):
                if len(mobile_digits) >= length:
                    potential_code = mobile_digits[:length]
                    try:
                        country = self.env['res.country'].search(
                            [('phone_code', '=', int(potential_code))], limit=1
                        )
                        if country:
                            if self.mobile_country_id != country:
                                self.mobile_country_id = country
                            return
                    except ValueError:
                        continue

    @api.constrains('phone', 'phone_country_id')
    def _check_phone_number_length(self):
        for partner in self:
            if partner.phone and partner.phone_country_id:
                national_number = re.sub(r'^\+?\d{1,4}\s*|\D', '', partner.phone).strip()
                if national_number and not (5 <= len(national_number) <= 15):
                    raise ValidationError(
                        _("The phone number for '%(partner_name)s' seems incorrect. "
                          "Please check the number length.",
                          partner_name=partner.name)
                    )

    @api.constrains('mobile', 'mobile_country_id')
    def _check_mobile_number_length(self):
        for partner in self:
            ctx = self.env.context
            is_user_context = (
                ctx.get('active_model') == 'res.users' or 
                ctx.get('params', {}).get('model') == 'res.users' or
                ctx.get('is_user_creation')
            )
            
            allow_placeholder = partner.user_ids or is_user_context
            
            if partner.mobile:
                if partner.mobile.strip() == '+':
                    if allow_placeholder:
                        continue
                    else:
                        raise ValidationError(_("Mobile Number is required. You cannot use just '+' for Contacts."))

                national_number = re.sub(r'^\+?\d{1,4}\s*|\D', '', partner.mobile).strip()
                if national_number and not (5 <= len(national_number) <= 15):
                    raise ValidationError(
                        _("The mobile number for '%(partner_name)s' seems incorrect. Length should be between 5 and 15 digits.",
                          partner_name=partner.name)
                    )
    def action_view_cars(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Cars of %s') % self.name,
            'res_model': 'customer.car',
            'view_mode': 'list,form',
            'domain': [('partner_id', '=', self.id)],
            'context': {'default_partner_id': self.id},
        }
    
    def _search_car_vins(self, operator, value):
        return [('customer_car_ids.vin', operator, value)]

    def _compute_car_vins(self):
        for partner in self:
            if partner.customer_car_ids:
                partner.car_vins = ', '.join(vin for vin in partner.customer_car_ids.mapped('vin') if vin)
            else:
                partner.car_vins = False

    def _search_date_from(self, operator, value):
        if value:
            return [('create_date', '>=', value)]
        return []
    
    def _search_date_to(self, operator, value):
        if value:
            end_date = fields.Date.from_string(value) + timedelta(days=1)
            return [('create_date', '<', end_date)]
        return []
    
    def _search_global(self, operator, value):
        if not value:
            return [('id', 'in', [])]
        search_value = value.strip()
        if not search_value:
            return [('id', 'in', [])]
        try:
            search_domains = [
                ('name', operator, search_value),
                ('phone', operator, search_value),
                ('mobile', operator, search_value),
                ('phone_country_id.name', 'ilike', search_value),
                ('mobile_country_id.name', 'ilike', search_value),                
                ('contact_source.name', operator, search_value),
                ('partner_custom_type', operator, search_value),
                ('customer_car_ids.vin', operator, search_value),
                ('customer_car_ids.brand_id.name', operator, search_value),
                ('customer_car_ids.model_id.name', operator, search_value),
                ('customer_car_ids.year', operator, search_value),                
            ]
            clean_phone = re.sub(r'[^0-9+]', '', search_value)
            if clean_phone and clean_phone != search_value:
                search_domains.append(('phone', operator, clean_phone))
                search_domains.append(('mobile', operator, clean_phone))
            domain = []
            if len(search_domains) > 1:
                domain.extend(['|'] * (len(search_domains) - 1))
            domain.extend(search_domains)            
            return domain            
        except Exception as e:
            _logger.error("Error in global search: %s", str(e))
            return [('id', 'in', [])]

    def _search_car_vins(self, operator, value):
        return [('customer_car_ids.vin', operator, value)]

    def _search_car_brand(self, operator, value):
        return [('customer_car_ids.brand_id.name', operator, value)]

    def _search_car_model(self, operator, value):
        return [('customer_car_ids.model_id.name', operator, value)]

    def _search_car_year(self, operator, value):
        return [('customer_car_ids.year', operator, value)]        

    @api.onchange('partner_custom_type')
    def _onchange_partner_custom_type_set_image(self):
        types_to_update = ['person', 'company' ,'garage', 'whole_sales', 'freelancer', 'wholesales']
        
        if self.partner_custom_type in types_to_update:
            image_path = file_path(f'custom_contact_type/static/img/{self.partner_custom_type}.png')
            if image_path:
                try:
                    with open(image_path, 'rb') as f:
                        self.image_1920 = base64.b64encode(f.read())
                except (IOError, OSError):
                    self.image_1920 = False
            else:
                self.image_1920 = False
        else:
            pass  

    def apply_default_image_on_existing(self):
            """
            Server action method to apply default images to existing records
            that don't have one.
            """
            types_to_update = ['person', 'company' ,'garage', 'whole_sales', 'freelancer', 'wholesales']

            for partner in self:
                if partner.partner_custom_type in types_to_update and not partner.image_1920:
                    try:
                        image_path_str = f'custom_contact_type/static/img/{partner.partner_custom_type}.png'
                        image_path = file_path(image_path_str)
                        
                        if image_path and os.path.exists(image_path):
                            with open(image_path, 'rb') as f:
                                image_data = base64.b64encode(f.read())
                                partner.write({'image_1920': image_data})
                        else:
                            _logger.warning(f"Image file not found for contact type '{partner.partner_custom_type}' at path: {image_path_str}")
                    except (IOError, OSError, FileNotFoundError) as e:
                        _logger.error(f"Error reading image for contact type {partner.partner_custom_type}: {e}")

    def _compute_first_car_details(self):
        for partner in self:
            partner.first_car_brand_name = False
            partner.first_car_model_name = False
            partner.first_car_brand_logo = False

            if partner.customer_car_ids:
                first_car = partner.customer_car_ids[0]
                partner.first_car_brand_name = first_car.brand_id.name
                partner.first_car_model_name = first_car.model_id.name
                correct_image_field_name = 'logo'
                if hasattr(first_car.brand_id, correct_image_field_name):
                    partner.first_car_brand_logo = getattr(first_car.brand_id, correct_image_field_name)

    def action_resequence_child_cars(self):
        """
        Server action to be called from the res.partner model.
        It finds all cars belonging to the selected partners and resequences them.
        """
        if not self:
            return
        Car = self.env['customer.car']
        Car._resequence_cars_for_partners(self)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Car sequences for the selected contacts have been successfully corrected.'),
                'type': 'success',
                'sticky': False,
            }
        }   

class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model_create_multi
    def create(self, vals_list):
        return super(ResUsers, self.with_context(is_user_creation=True)).create(vals_list)