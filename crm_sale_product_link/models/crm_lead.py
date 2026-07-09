from odoo import api, fields, models, _
from odoo.exceptions import UserError


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    sale_order_id = fields.Many2one('sale.order', string='Linked Sales Order', copy=False)
    selected_customer_car_id = fields.Many2one(
        'customer.car',
        string='Customer Car',
        domain="[('partner_id', '=', partner_id)]"
    )

    def _sales_sync_stage_names(self):
        return {'proposal sent', 'waiting for response'}

    def _get_sales_sync_stage_name(self):
        self.ensure_one()
        return (self.stage_id.name or '').strip().lower() if self.stage_id else ''

    def _is_won_stage(self, stage=False):
        self.ensure_one()
        stage_record = stage or self.stage_id
        if not stage_record:
            return False
        if hasattr(stage_record, 'is_won') and stage_record.is_won:
            return True
        return 'won' in (stage_record.name or '').strip().lower()

    def _confirm_linked_sale_order_if_won(self):
        self.ensure_one()
        if not self.sale_order_id:
            return False
        if self.sale_order_id.state in ('draft', 'sent'):
            self.sale_order_id.with_context(skip_opportunity_win=True).action_confirm()
            return True
        return False

    def _mark_opportunity_as_won(self):
        self.ensure_one()
        if self.stage_id and 'lost' in (self.stage_id.name or '').lower():
            return False
        won_stage = self.env['crm.stage'].search([('name', '=ilike', 'Won')], limit=1)
        if won_stage:
            self.write({'stage_id': won_stage.id, 'probability': 100})
            return True
        return False

    def action_set_won(self):
        return super().action_set_won()

    def _cancel_linked_sale_order(self):
        self.ensure_one()
        if not self.sale_order_id:
            return False
        if self.sale_order_id.state in ('draft', 'sent', 'sale'):
            self.sale_order_id.action_cancel()
            return True
        return False

    '''def _get_matching_product_for_customer_need_line(self, line):
        self.ensure_one()
        reference_name = False
        if line.reference and line.reference.name:
            reference_name = line.reference.name.strip()
        if not reference_name:
            return False

        product = self.env['product.product'].search([
            ('default_code', '=ilike', reference_name)
        ], limit=1)
        if product:
            return product

        product = self.env['product.product'].search([
            ('barcode', '=ilike', reference_name)
        ], limit=1)
        if product:
            return product

        product = self.env['product.product'].search([
            ('name', '=ilike', reference_name)
        ], limit=1)
        return product or False'''

    def _get_matching_product_for_customer_need_line(self, line):
        self.ensure_one()
        
        if line.reference:
            if line.reference._name == 'product.product':
                return line.reference
            if line.reference._name == 'product.on.hold':
                ref = line.reference.reference or line.reference.product_name or line.reference.epc_name
                if ref:
                    ref = ref.strip()
                    product = self.env['product.product'].search([
                        ('default_code', '=ilike', ref)
                    ], limit=1)
                    if product:
                        return product
                    product = self.env['product.product'].search([
                        ('barcode', '=ilike', ref)
                    ], limit=1)
                    if product:
                        return product
                    product = self.env['product.product'].search([
                        ('name', '=ilike', ref)
                    ], limit=1)
                    if product:
                        return product
                return False
            return False
        
        reference_name = line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.unlisted_reference.strip() if getattr(line, 'unlisted_reference', False) else False)
        
        # Determine the name to use if a search fails or no reference exists
        product_name = reference_name
        if not product_name:
            if hasattr(line, 'spare_name_id') and line.spare_name_id:
                product_name = line.spare_name_id.name
            elif hasattr(line, 'spare_name') and line.spare_name:
                product_name = line.spare_name
            elif hasattr(line, 'epc') and line.epc:
                product_name = line.epc
            else:
                product_name = _('Unknown Part')
                
        # 1. Search by exact reference / barcode / name
        if reference_name:
            product = self.env['product.product'].search([
                ('default_code', '=ilike', reference_name)
            ], limit=1)
            if product:
                return product
            product = self.env['product.product'].search([
                ('barcode', '=ilike', reference_name)
            ], limit=1)
            if product:
                return product
            product = self.env['product.product'].search([
                ('name', '=ilike', reference_name)
            ], limit=1)
            if product:
                return product
                
        # 2. Search by fallback name
        product = self.env['product.product'].search([
            ('name', '=ilike', product_name)
        ], limit=1)
        if product:
            return product
            
        # 3. FIX FOR ODOO 18: Use 'type' and 'is_storable' instead of 'detailed_type'
        product_vals = {
            'name': product_name,
            'type': 'consu',         
            'is_storable': False,    
            'list_price': line.price or 0.0,
            'standard_price': line.cost or 0.0,
        }
        
        if reference_name:
            product_vals['default_code'] = reference_name
            
        # Create as a placeholder when originating from a customer need
        new_product = self.env['product.product'].with_context(
            customer_need_reference_placeholder=True,
            customer_need_lead_id=self.id
        ).create(product_vals)
        return new_product

    def _get_customer_need_line_display_name(self, line):
        self.ensure_one()
        parts = []
        spare_name = line.spare_name_id.name if line.spare_name_id else line.spare_name
        if spare_name:
            parts.append(spare_name)
        reference_name = line._get_reference_string() if hasattr(line, '_get_reference_string') else (
            line.reference.display_name if line.reference else line.unlisted_reference
        )
        if reference_name:
            parts.append(f"Ref: {reference_name}")
        if line.epc:
            parts.append(f"EPC: {line.epc}")
        if line.cost is not None:
            parts.append(f"Cost: {line.cost}")
        if line.price is not None:
            parts.append(f"Price: {line.price}")
        if line.quantity:
            parts.append(f"Qty: {line.quantity}")
        if line.car_id:
            parts.append(f"Car: {line.car_id.name}")
        if line.vendor_company_id:
            parts.append(f"Vendor: {line.vendor_company_id.name}")
        if line.nature_of_the_part:
            nature = dict(line._fields['nature_of_the_part'].selection).get(line.nature_of_the_part, line.nature_of_the_part)
            parts.append(f"Nature: {nature}")
        if line.expected_delivery_date:
            parts.append(f"Delivery: {line.expected_delivery_date}")
        if line.description:
            parts.append(line.description)
        return ' | '.join(parts) or _('Customer Need')

    def _prepare_sale_line_vals_from_need(self, line):
        """Build sale.order.line vals that fully mirror a customer.need.line,
        so the order line carries everything needed for invoice/proposal
        generation without referencing the opportunity afterwards."""
        self.ensure_one()
        product = self._get_matching_product_for_customer_need_line(line)

        nature_display = ''
        if line.nature_of_the_part:
            nature_display = dict(
                line._fields['nature_of_the_part'].selection
            ).get(line.nature_of_the_part, line.nature_of_the_part)

        spare_name = (
            line.spare_name_id.name if getattr(line, 'spare_name_id', False)
            else getattr(line, 'spare_name', '')
        ) or ''

        car_chassis = ''
        if getattr(line, 'car_id', False) and line.car_id.vin:
            car_chassis = line.car_id.vin

        return {
            'product_id': product.id if product else False,
            'product_internal_reference': product.default_code or '' if product else '',
            'epc': line.epc or '',
            'name': self._get_customer_need_line_display_name(line),
            'product_uom_qty': line.quantity or 1.0,
            # Use the raw unit price and let the 'discount' field handle the
            # percentage - applying it twice (here and via the discount field)
            # was double-discounting the line.
            'price_unit': line.price or 0.0,
            'discount': line.discount or 0.0,
            'cost': line.cost or 0.0,
            'spare_name': spare_name,
            'nature_of_the_part': nature_display,
            'car_brand_name': line.car_brand_name or '',
            'car_model_name': line.car_model_name or '',
            'car_chassis': car_chassis,
            'expected_delivery_date': line.expected_delivery_date or False,
            'selected_customer_car_id': line.car_id.id if getattr(line, 'car_id', False) else False,
        }

    def _sync_sale_order_lines_from_customer_needs(self):
        self.ensure_one()
        if not self.sale_order_id:
            return False
        if self.sale_order_id.state not in ('draft', 'sent'):
            return False

        line_vals = [
            (0, 0, self._prepare_sale_line_vals_from_need(line))
            for line in self.customer_need_line_ids
        ]

        self.sale_order_id.write({'order_line': [(5, 0, 0)] + line_vals})
        return True

    def _create_sale_order_from_opportunity(self):
        self.ensure_one()
        if self.sale_order_id:
            return self.sale_order_id
        if not self.partner_id:
            raise UserError(_('An opportunity needs a contact before a sales order can be created.'))
        if not self.customer_need_line_ids:
            raise UserError(_('An opportunity needs at least one customer need line before creating a sales order.'))

        order = self.env['sale.order'].create({
            'partner_id': self.partner_id.id,
            'opportunity_id': self.id,
            'origin': self.name,
            'user_id': self.user_id.id or self.env.user.id,
            'company_id': self.company_id.id or self.env.company.id,
            'date_order': fields.Datetime.now(),
        })
        self.write({'sale_order_id': order.id})
        # Build the lines through the same helper used for ongoing syncs, so
        # there's a single source of truth for the need-line -> order-line mapping.
        self._sync_sale_order_lines_from_customer_needs()
        return order

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for lead in records.filtered(lambda rec: rec.type == 'opportunity'):
            stage_name = lead._get_sales_sync_stage_name()
            if stage_name in lead._sales_sync_stage_names():
                lead._create_sale_order_from_opportunity()
        return records

    def write(self, vals):
        res = super().write(vals)
        if 'stage_id' in vals or 'customer_need_line_ids' in vals:
            for lead in self:
                stage_name = lead._get_sales_sync_stage_name()
                if lead.sale_order_id and lead.sale_order_id.state in ('draft', 'sent'):
                    lead._sync_sale_order_lines_from_customer_needs()
                if lead.sale_order_id and 'lost' in stage_name:
                    lead._cancel_linked_sale_order()
        return res
