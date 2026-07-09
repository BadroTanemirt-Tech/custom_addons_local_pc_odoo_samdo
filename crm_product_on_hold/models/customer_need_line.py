from odoo import models, fields, api, _
from odoo.exceptions import UserError
import logging

_logger = logging.getLogger(__name__)


class CustomerNeedLine(models.Model):
    _inherit = 'customer.need.line'

    product_on_hold_id = fields.Many2one('product.on.hold', string='Product On Hold', readonly=True)

    def _find_inventory_product_by_reference(self, ref):
        if not ref:
            return False
        product = self.env['product.product'].search([
            ('default_code', '=ilike', ref),
            ('is_customer_need_reference_placeholder', '=', False),
        ], limit=1)
        if not product:
            template = self.env['product.template'].search([('default_code', '=ilike', ref)], limit=1)
            if template:
                product = template.product_variant_ids.filtered(lambda p: not p.is_customer_need_reference_placeholder)[:1]
        return product

    def _get_existing_product_on_hold(self, ref):
        if not ref or not self.lead_id or not self.lead_id.id:
            return False
        return self.env['product.on.hold'].search([
            ('lead_id', '=', self.lead_id.id),
            ('reference', '=ilike', ref),
            ('status', '=', 'on_hold')
        ], limit=1)

    def _get_active_reference_text(self):
        self.ensure_one()
        if self.reference:
            if self.reference._name == 'product.product':
                return self.reference.default_code or self.reference.name
            if self.reference._name == 'product.on.hold':
                return self.reference.reference or self.reference.product_name or self.reference.epc_name
            return self.reference.display_name
        return self.unlisted_reference

    def _should_create_product_on_hold(self):
        return not self.env.context.get('skip_create_product_on_hold')

    '''def _create_product_on_hold_if_missing(self):
        for line in self:
            if not line.reference:
                continue
            if not line.lead_id or not line.lead_id.id:
                continue
            ref = (line.reference or '').strip()
            if not ref:
                continue
            if line.product_on_hold_id and line.product_on_hold_id.reference and line.product_on_hold_id.reference.strip().lower() != ref.lower():
                line.product_on_hold_id = False
            if line.product_on_hold_id:
                continue
            if line._find_inventory_product_by_reference(ref):
                continue
            if not line.epc or (not line.spare_name_id and not line.spare_name):
                continue
            existing_poh = line._get_existing_product_on_hold(ref)
            if existing_poh:
                line.product_on_hold_id = existing_poh.id
                continue
            line.action_create_product_on_hold()'''
    def _create_product_on_hold_if_missing(self):
        for line in self:
            ref = line._get_active_reference_text()
            if not ref:
                continue
            ref = ref.strip()
            if not line.lead_id or not line.lead_id.id:
                continue
            
            if line.product_on_hold_id and line.product_on_hold_id.reference and line.product_on_hold_id.reference.strip().lower() != ref.lower():
                line.product_on_hold_id = False
            
            reference_is_placeholder = bool(line.reference and getattr(line.reference, 'is_customer_need_reference_placeholder', False))
            if line.reference and line.reference._name == 'product.on.hold':
                line.product_on_hold_id = line.reference.id
                continue
            if line.product_on_hold_id or (line.reference and not reference_is_placeholder):
                continue

            existing_poh = line._get_existing_product_on_hold(ref)
            if existing_poh:
                line.product_on_hold_id = existing_poh.id
                if line.epc and existing_poh.epc_name != line.epc:
                    existing_poh.epc_name = line.epc
                if line.spare_name_id or line.spare_name:
                    existing_poh.product_name = line.spare_name_id.name if line.spare_name_id else line.spare_name
                continue

            if not line.epc or (not line.spare_name_id and not line.spare_name):
                continue
            line.action_create_product_on_hold()


    '''@api.onchange('reference')
    def _onchange_reference_fill_from_product(self):
        if not self.reference:
            return
        ref = (self.reference or '').strip()
        if not ref:
            return

        product = self._find_inventory_product_by_reference(ref)
        if product:
            tmpl = product.product_tmpl_id if hasattr(product, 'product_tmpl_id') else product
            if tmpl and tmpl.epc:
                self.epc = tmpl.epc
            if tmpl and tmpl.name:
                m2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(tmpl.name)
                if m2:
                    self.spare_name_id = m2.id
            return

        existing_poh = self._get_existing_product_on_hold(ref)
        if existing_poh:
            self.product_on_hold_id = existing_poh.id
            return

        # If the reference is not found in Inventory, do not clear existing
        # EPC / Spare Name values. Preserve manual values so the line can
        # continue to create Product On Hold after save.
        return'''

    @api.model_create_multi
    def create(self, vals_list):
        new_lines = super(CustomerNeedLine, self).create(vals_list)
        if new_lines._should_create_product_on_hold():
            new_lines._create_product_on_hold_if_missing()
        return new_lines

    def write(self, vals):
        result = super(CustomerNeedLine, self).write(vals)
        if self._should_create_product_on_hold():
            self._create_product_on_hold_if_missing()
        return result

    '''def action_create_product_on_hold(self):
        self.ensure_one()
        if not self.reference:
            raise UserError(_('Please enter a Part Number before creating a product on hold.'))
        if not self.lead_id:
            raise UserError(_('Please save the opportunity before creating a product on hold.'))

        ref = (self.reference or '').strip()
        product = self._find_inventory_product_by_reference(ref)
        if product:
            tmpl = product.product_tmpl_id if hasattr(product, 'product_tmpl_id') else product
            if tmpl and tmpl.epc:
                self.epc = tmpl.epc
            if tmpl and tmpl.name:
                m2 = self.env['spare.part.master.name.v2']._get_or_create_master_name_v2(tmpl.name)
                if m2:
                    self.spare_name_id = m2.id
            return True

        existing_poh = self._get_existing_product_on_hold(ref)
        if existing_poh:
            self.product_on_hold_id = existing_poh.id
            return True

        if not self.epc:
            raise UserError(_('Please enter an EPC before creating Product On Hold.'))
        if not self.spare_name_id and not self.spare_name:
            raise UserError(_('Please enter a Spare Name before creating Product On Hold.'))

        product_name = self.spare_name_id.name if self.spare_name_id else self.spare_name
        values = {
            'reference': self.reference,
            'epc_name': self.epc,
            'product_name': product_name,
            'product_type': 'goods',
            'lead_id': self.lead_id.id,
            'status': 'on_hold',
        }
        poh = self.env['product.on.hold'].create(values)
        self.product_on_hold_id = poh.id
        return True'''
    def action_create_product_on_hold(self):
        self.ensure_one()
        ref = self._get_active_reference_text()
        
        if not ref:
            raise UserError(_('Please enter a Part Number before creating a product on hold.'))
        if not self.lead_id:
            raise UserError(_('Please save the opportunity before creating a product on hold.'))

        if self.reference:
            if self.reference._name == 'product.on.hold':
                self.product_on_hold_id = self.reference.id
                return True
            if not getattr(self.reference, 'is_customer_need_reference_placeholder', False):
                return True

        product = self._find_inventory_product_by_reference(ref)
        if product:
            self.with_context(skip_create_product_on_hold=True).write({
                'reference': (product._name, product.id),
                'unlisted_reference': False,
            })
            return True

        existing_poh = self._get_existing_product_on_hold(ref)
        if existing_poh:
            self.with_context(skip_create_product_on_hold=True).write({
                'product_on_hold_id': existing_poh.id,
            })
            return True

        if not self.epc:
            raise UserError(_('Please enter an EPC before creating Product On Hold.'))
        if not self.spare_name_id and not self.spare_name:
            raise UserError(_('Please enter a Spare Name before creating Product On Hold.'))

        product_name = self.spare_name_id.name if self.spare_name_id else self.spare_name
        values = {
            'reference': ref,
            'epc_name': self.epc,
            'product_name': product_name,
            'product_type': 'goods',
            'lead_id': self.lead_id.id,
            'status': 'on_hold',
        }
        poh = self.env['product.on.hold'].create(values)
        self.product_on_hold_id = poh.id
        return True