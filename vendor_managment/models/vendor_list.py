import logging
from odoo import models, fields, api
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

class VendorCompany(models.Model):
    _name = 'vendor.company'
    _description = 'Vendor Company'
    _order = 'name'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Company Name', required=True, tracking=True)
    logo_company_vendor = fields.Image(
        string='Logo',
        max_width=128,
        max_height=128,
        #tracking=True,
        help='Company logo shown on Kanban cards.'
    )
    vendor_names_display = fields.Char(
        string='Vendor Names',
        compute='_compute_vendor_names_display',
        store=True,
        readonly=True,
        help='Comma-separated list of the associated vendor names.'
    )
    brand_dealing = fields.Many2many('car.brand', string='Brand Dealing', tracking=True)
    vendor_type = fields.Selection([
        ('dealer', 'Dealer'),
        ('shops', 'Shops'),
        ('import', 'Import')
    ], string='Type', tracking=True)
    dealer_discount_type = fields.Selection([
        ('manual', 'Discount Manual'),
        ('fixed', 'Discount (%)')
    ], string='Discount Type', tracking=True)
    manual_discount = fields.Float(
        string='Discount',
        digits=(16, 2),
        tracking=True,
        help='Manual discount to apply for this vendor.'
    )
    fixed_discount = fields.Selection(
        [(str(value), f"{value}%") for value in range(5, 55, 5)],
        string='Fixed Discount',
        tracking=True,
        help='Fixed discount percentage for dealer companies.'
    )        
    part_category_id = fields.Many2one('vendor.part.category', string='Part Category', tracking=True)
    deals_in_dollar = fields.Boolean(
        string='Deals in Dollar',
        default=False,
        tracking=True,
        help="Check this if the company deals in US Dollars"
    )
    email = fields.Char(string='Email', tracking=True)
    location = fields.Char(string='Location', tracking=True)
    vendor_ids = fields.One2many('vendor.list.names', 'company_id', string='Vendors')

    @api.depends('vendor_ids.name')
    def _compute_vendor_names_display(self):
        for record in self:
            names = record.vendor_ids.mapped('name')
            record.vendor_names_display = ', '.join([name for name in names if name])

    def _prepare_res_partner_vals(self):
        self.ensure_one()
        vals = {
            'name': self.name.strip() if self.name else False,
            'partner_custom_type': 'vendor_company',
            'is_crm_vendor': True,
            'supplier_rank': 1,
            'email': self.email.strip() if self.email else False,
            'mobile': '+',
            'custom_street': self.location.strip() if self.location else False,
            'brand_dealing': [(6, 0, self.brand_dealing.ids)],
            'vendor_type': self.vendor_type,
            'dealer_discount_type': self.dealer_discount_type,
            'manual_discount': self.manual_discount,
            'fixed_discount': self.fixed_discount,
            'part_category_id': self.part_category_id.id if self.part_category_id else False,
            'deals_in_dollar': self.deals_in_dollar,
        }
        if self.logo_company_vendor:
            vals['image_1920'] = self.logo_company_vendor
        return vals

    def _find_existing_partner(self):
        domain = []
        if self.email:
            domain.append(('email', '=', self.email.strip()))
        if domain:
            partner = self.env['res.partner'].search(domain, limit=1)
            if partner:
                return partner
        if self.name:
            return self.env['res.partner'].search([('name', '=ilike', self.name.strip())], limit=1)
        return self.env['res.partner']

    def _ensure_res_partner(self):
        partners = self.env['res.partner']
        for company in self:
            existing_partner = company._find_existing_partner()
            vals = company._prepare_res_partner_vals()
            if existing_partner and existing_partner.exists():
                existing_partner.with_context(skip_crm_partner_sync=True).write(vals)
                partners |= existing_partner
            else:
                partners |= self.env['res.partner'].with_context(skip_crm_partner_sync=True).create(vals)
        return partners

    @api.model_create_multi
    def create(self, vals_list):
        companies = super().create(vals_list)
        companies._ensure_res_partner()
        return companies

    def write(self, vals):
        result = super().write(vals)
        if self._context.get('skip_crm_partner_sync'):
            return result
        self._ensure_res_partner()
        return result


class VendorPartCategory(models.Model):
    _name = 'vendor.part.category'
    _description = 'Vendor Part Category'
    _order = 'name'

    name = fields.Char(string='Name', required=True)


class VendorListNames(models.Model):
    _name = 'vendor.list.names'
    _description = 'Vendor List Names'
    _order = 'sequence, company_name, name'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'complete_name'

    complete_name = fields.Char(string='Complete Name', compute='_compute_complete_name', store=True, readonly=True)

    @api.depends('company_id.name', 'company_name', 'name')
    def _compute_complete_name(self):
        """Computes the complete name by combining company and vendor name."""
        _logger.info("🟢 Recomputing complete_name for %d records.", len(self))
        for record in self:
            company = record.company_id.name or record.company_name or ''
            vendor = record.name or ''
            _logger.info(f"  - Record ID {record.id}: Company='{company}', Vendor='{vendor}'")
            name_parts = []
            if company.strip():
                name_parts.append(company.strip())
            if vendor.strip():
                name_parts.append(vendor.strip())
            display_name = " - ".join(name_parts)
            if not display_name.strip():
                display_name = f"Vendor-{record.id}"
            record.complete_name = display_name
            _logger.info(f"  ✅ Result for ID {record.id}: '{display_name}'")

    sequence = fields.Integer(
        string='Sequence',
        default=1,
        help="Gives the sequence order when displaying a list of vendors.",
        index=True
    )
    name = fields.Char(string='Vendor Name', copy=False, index=True, store=True, tracking=True)
    company_id = fields.Many2one(
        'vendor.company',
        string='Company',
        required=True,
        ondelete='cascade',
        tracking=True
    )
    company_name = fields.Char(string='Company Name', index=True, store=True, tracking=True)
    brand_dealing = fields.Many2many('car.brand', string='Brand Dealing', tracking=True)
    contact = fields.Char(string='Contact', store=True, tracking=True)
    whatsapp = fields.Char(string='WhatsApp', store=True, tracking=True)

    email = fields.Char(string='Email', store=True, tracking=True)
    wechat = fields.Char(string='WeChat', store=True, tracking=True)
    location = fields.Char(string='Location', store=True, tracking=True)

    vendor_type = fields.Selection([
        ('dealer', 'Dealer'),
        ('shops', 'Shops'),
        ('import', 'Import')
    ], string='Type', store=True, tracking=True)
    deals_in_dollar = fields.Boolean(
        string='Deals in Dollar',
        default=False,
        tracking=True,
        help="Check this if the vendor deals in US Dollars"
    )

    def _find_existing_partner(self, email=None, mobile=None, name=None):
        if mobile:
            mobile_val = mobile.strip() if isinstance(mobile, str) else mobile
            if mobile_val:
                partner = self.env['res.partner'].search([
                    ('mobile', '=', mobile_val),
                    ('partner_custom_type', '!=', 'vendor_company')
                ], limit=1)
                if partner:
                    return partner

        if email:
            email_val = email.strip() if isinstance(email, str) else email
            if email_val:
                partner = self.env['res.partner'].search([
                    ('email', '=', email_val),
                    ('partner_custom_type', '!=', 'vendor_company')
                ], limit=1)
                if partner:
                    return partner

        if name:
            partner = self.env['res.partner'].search([
                ('name', '=ilike', name.strip()),
                ('partner_custom_type', '!=', 'vendor_company')
            ], limit=1)
            if partner:
                return partner

        return self.env['res.partner']

    def _prepare_res_partner_vals(self):
        self.ensure_one()
        company_partner = self.company_id._ensure_res_partner()[:1] if self.company_id else False
        vals = {
            'name': (self.name or self.complete_name).strip() if (self.name or self.complete_name) else False,
            'partner_custom_type': 'vendor_person',
            'crm_vendor_id': self.id,
            'is_crm_vendor': True,
            'supplier_rank': 1,
            'email': self.email.strip() if self.email else False,
            'mobile': self.contact.strip() if self.contact and self.contact.strip() != '+' else '+',
            'vendor_whatsapp': self.whatsapp.strip() if self.whatsapp else False,
            'vendor_wechat': self.wechat.strip() if self.wechat else False,
            'custom_street': self.location.strip() if self.location else False,
            'parent_id': company_partner.id if company_partner else False,
            'brand_dealing': [(6, 0, self.brand_dealing.ids)],
            'vendor_type': self.vendor_type,
            'deals_in_dollar': self.deals_in_dollar,
        }
        return vals

    def _create_or_update_res_partner(self):
        self.ensure_one()
        existing_partner = self.env['res.partner'].search([('crm_vendor_id', '=', self.id)], limit=1)
        if not existing_partner:
            existing_partner = self._find_existing_partner(email=self.email, mobile=self.contact, name=self.complete_name)
        vals = self._prepare_res_partner_vals()
        if existing_partner and existing_partner.exists():
            if existing_partner.crm_vendor_id and existing_partner.crm_vendor_id != self:
                _logger.warning(
                    "Duplicate CRM vendor partner detected for vendor list record %s: existing partner %s already linked to crm_vendor_id %s",
                    self.id, existing_partner.id, existing_partner.crm_vendor_id.id
                )
            existing_partner.with_context(skip_crm_partner_sync=True).write(vals)
            return existing_partner
        return self.env['res.partner'].with_context(skip_crm_partner_sync=True).create(vals)

    def _sync_to_contacts(self):
        if self._context.get('skip_crm_partner_sync'):
            return self.env['res.partner']
        partners = self.env['res.partner']
        for record in self:
            partners |= record._create_or_update_res_partner()
        return partners

    @api.model_create_multi
    def create(self, vals_list):
        """Create vendors with automatic sequence assignment"""
        for vals in vals_list:
            if 'name' in vals and vals.get('name'):
                if isinstance(vals['name'], str):
                    vals['name'] = vals['name'].strip()
                else:
                    vals['name'] = str(vals['name']).strip()
            if 'sequence' not in vals or not vals.get('sequence'):
                last = self.search([], order='sequence desc', limit=1)
                vals['sequence'] = last.sequence + 1 if last else 1        
        _logger.info(f"Creating {len(vals_list)} vendors")
        vendors = super().create(vals_list)
        vendors._sync_to_contacts()
        return vendors

    def write(self, vals):
        """Handle write operations with data cleaning"""
        if 'name' in vals and vals.get('name'):
            if isinstance(vals['name'], str):
                vals['name'] = vals['name'].strip()
            else:
                vals['name'] = str(vals['name']).strip()        
        string_fields = ['company_name', 'contact', 'whatsapp', 'email', 'wechat', 'location']
        for field in string_fields:
            if field in vals and vals.get(field):
                if isinstance(vals[field], str):
                    vals[field] = vals[field].strip()
                elif vals[field] is not None:
                    try:
                        vals[field] = str(vals[field]).strip()
                    except:
                        vals[field] = ''                        
        res = super().write(vals)
        if self._context.get('skip_crm_partner_sync'):
            return res
        self._sync_to_contacts()
        return res

    def unlink(self):
        """Handle vendor deletion and sequence reordering"""
        _logger.info(f"Deleting {len(self)} vendors")
        result = super().unlink()
        self._reorder_sequences()
        return result

    @api.model
    def _reorder_sequences(self):
        """Reorder all sequences sequentially"""
        vendors = self.search([], order='id')
        for index, vendor in enumerate(vendors, 1):
            if vendor.sequence != index:
                vendor.sequence = index
        _logger.info(f"Reordered sequences for {len(vendors)} vendors")

    @api.model
    def migrate_to_res_partners(self):
        """Migrate CRM vendor records to res.partner and update CRM lead links."""
        self.migrate_to_companies()
        company_partners = self.env['vendor.company'].search([])._ensure_res_partner()
        vendors = self.search([])
        created = 0
        updated = 0
        for vendor in vendors:
            partner = vendor._create_or_update_res_partner()
            if partner:
                if partner.create_date == partner.write_date:
                    created += 1
                else:
                    updated += 1

        lines = self.env['customer.need.line'].search([('vendor_company_id', 'in', vendors.ids)])
        partner_map = {partner.crm_vendor_id.id: partner for partner in self.env['res.partner'].search([('crm_vendor_id', 'in', vendors.ids)])}
        lines_updated = 0
        for line in lines:
            partner = partner_map.get(line.vendor_company_id.id)
            if partner:
                line.vendor_partner_id = partner.id
                line.supplier = partner.display_name
                lines_updated += 1

        _logger.info(
            "CRM vendor partner migration completed: %s companies, %s vendors, %s customer need lines updated.",
            len(company_partners), created + updated, lines_updated
        )
        return {
            'companies': len(company_partners),
            'partners_created_or_updated': created + updated,
            'customer_need_lines_updated': lines_updated,
        }

    @api.model
    def get_next_available_sequence(self):
        """Get the next available sequence number"""
        all_sequences = self.search([]).mapped('sequence')
        if not all_sequences:
            return 1        
        max_sequence = max(all_sequences)
        for i in range(1, max_sequence + 2):
            if i not in all_sequences:
                return i
        return max_sequence + 1

    @api.model
    def _search_display_name(self, operator, value):
        domain = [
            '|', '|', '|',
            ('company_id.name', operator, value),
            ('company_name', operator, value),
            ('name', operator, value),
            ('company_id.brand_dealing.name', operator, value),
        ]
        return domain

    @api.onchange('company_id')
    def _onchange_company_id(self):
        for record in self:
            if record.company_id:
                record.company_name = record.company_id.name

    def _find_existing_partner(self, email=None, mobile=None, name=None):
        if mobile:
            mobile_val = mobile.strip() if isinstance(mobile, str) else mobile
            if mobile_val:
                partner = self.env['res.partner'].search([
                    ('mobile', '=', mobile_val),
                    ('partner_custom_type', '!=', 'vendor_company')
                ], limit=1)
                if partner:
                    return partner

        if email:
            email_val = email.strip() if isinstance(email, str) else email
            if email_val:
                partner = self.env['res.partner'].search([
                    ('email', '=', email_val),
                    ('partner_custom_type', '!=', 'vendor_company')
                ], limit=1)
                if partner:
                    return partner

        if name:
            partner = self.env['res.partner'].search([
                ('name', '=ilike', name.strip()),
                ('partner_custom_type', '!=', 'vendor_company')
            ], limit=1)
            if partner:
                return partner

        return self.env['res.partner']

    def _prepare_res_partner_vals(self):
        self.ensure_one()
        company_partner = self.company_id._ensure_res_partner()[:1] if self.company_id else False
        vals = {
            'name': (self.name or self.complete_name).strip() if (self.name or self.complete_name) else False,
            'partner_custom_type': 'vendor_person',
            'crm_vendor_id': self.id,
            'is_crm_vendor': True,
            'supplier_rank': 1,
            'email': self.email.strip() if self.email else False,
            'mobile': self.contact.strip() if self.contact and self.contact.strip() != '+' else '+',
            'vendor_whatsapp': self.whatsapp.strip() if self.whatsapp else False,
            'vendor_wechat': self.wechat.strip() if self.wechat else False,
            'custom_street': self.location.strip() if self.location else False,
            'parent_id': company_partner.id if company_partner else False,
            'brand_dealing': [(6, 0, self.brand_dealing.ids)],
            'vendor_type': self.vendor_type,
            'deals_in_dollar': self.deals_in_dollar,
        }
        return vals

    def _create_or_update_res_partner(self):
        self.ensure_one()
        existing_partner = self.env['res.partner'].search([('crm_vendor_id', '=', self.id)], limit=1)
        if not existing_partner:
            existing_partner = self._find_existing_partner(email=self.email, mobile=self.contact, name=self.complete_name)
        vals = self._prepare_res_partner_vals()
        if existing_partner and existing_partner.exists():
            if existing_partner.crm_vendor_id and existing_partner.crm_vendor_id != self:
                _logger.warning(
                    "Duplicate CRM vendor partner detected for vendor list record %s: existing partner %s already linked to crm_vendor_id %s",
                    self.id, existing_partner.id, existing_partner.crm_vendor_id.id
                )
            existing_partner.with_context(skip_crm_partner_sync=True).write(vals)
            return existing_partner
        return self.env['res.partner'].with_context(skip_crm_partner_sync=True).create(vals)

    def _sync_to_contacts(self):
        if self._context.get('skip_crm_partner_sync'):
            return self.env['res.partner']
        partners = self.env['res.partner']
        for record in self:
            partners |= record._create_or_update_res_partner()
        return partners

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'name' in vals and vals.get('name'):
                if isinstance(vals['name'], str):
                    vals['name'] = vals['name'].strip()
                else:
                    vals['name'] = str(vals['name']).strip()
            if 'sequence' not in vals or not vals.get('sequence'):
                last = self.search([], order='sequence desc', limit=1)
                vals['sequence'] = last.sequence + 1 if last else 1        
        _logger.info(f"Creating {len(vals_list)} vendors")
        vendors = super().create(vals_list)
        vendors._sync_to_contacts()
        return vendors

    def write(self, vals):
        """Handle write operations with data cleaning"""
        if 'name' in vals and vals.get('name'):
            if isinstance(vals['name'], str):
                vals['name'] = vals['name'].strip()
            else:
                vals['name'] = str(vals['name']).strip()        
        string_fields = ['company_name', 'contact', 'whatsapp', 'email', 'wechat', 'location']
        for field in string_fields:
            if field in vals and vals.get(field):
                if isinstance(vals[field], str):
                    vals[field] = vals[field].strip()
                elif vals[field] is not None:
                    try:
                        vals[field] = str(vals[field]).strip()
                    except:
                        vals[field] = ''                        
        res = super().write(vals)
        if self._context.get('skip_crm_partner_sync'):
            return res
        self._sync_to_contacts()
        return res

    def unlink(self):
        """Handle vendor deletion and sequence reordering"""

    @api.model
    def migrate_to_companies(self):
        old_vendors = self.search([])
        company_map = {}
        companies_created = 0
        vendors_updated = 0

        for vendor in old_vendors:
            if vendor.company_id:
                vendors_updated += 1
                continue

            company_name = (vendor.company_name or '').strip() or 'Unknown Company'
            company_key = company_name.lower()
            company = company_map.get(company_key)
            if not company:
                company = self.env['vendor.company'].search([('name', '=ilike', company_name)], limit=1)
                if not company:
                    company = self.env['vendor.company'].create({
                        'name': company_name,
                        'brand_dealing': [(6, 0, vendor.brand_dealing.ids)],
                        'vendor_type': vendor.vendor_type,
                        'deals_in_dollar': vendor.deals_in_dollar,
                        'location': vendor.location,
                        'email': vendor.email,
                    })
                    companies_created += 1
                company_map[company_key] = company

            vendor.write({'company_id': company.id})
            vendors_updated += 1

        return {
            'companies_created': companies_created,
            'vendors_updated': vendors_updated,
        }
