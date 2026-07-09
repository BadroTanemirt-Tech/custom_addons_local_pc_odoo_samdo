from odoo import api, fields, models
import logging
import traceback


class ProductProduct(models.Model):
    _inherit = 'product.product'

    is_customer_need_reference_placeholder = fields.Boolean(
        string='Customer Need Reference Placeholder',
        default=False,
        help='Marker for products created temporarily from customer needs when the reference is not found in inventory.',
    )

    @api.model
    def name_create(self, name):
        if self.env.context.get('customer_need_reference_placeholder') or self.env.context.get('customer_need_lead_id'):
            name = (name or '').strip()
            if not name:
                return super(ProductProduct, self).name_create(name)

            existing = self.search([('default_code', '=ilike', name)], limit=1)
            if existing:
                return existing.id, existing.display_name

            product = self.create({
                'name': name,
                'default_code': name,
                'type': 'consu',
                'is_storable': False,
                'sale_ok': False,
                'purchase_ok': False,
                'active': False,
                'is_customer_need_reference_placeholder': True,
            })
            return product.id, product.display_name
        return super(ProductProduct, self).name_create(name)

    @api.model_create_multi
    def create(self, vals_list):
        # If creation is triggered from a Customer Need context, ensure created
        # products are placeholders (inactive, not sale/purchaseable, not storable).
        placeholder_context = self.env.context.get('customer_need_reference_placeholder') or self.env.context.get('customer_need_lead_id')
        if placeholder_context:
            for vals in vals_list:
                if not vals.get('is_customer_need_reference_placeholder'):
                    vals['is_customer_need_reference_placeholder'] = True
                # Only set these defaults if the caller didn't explicitly specify them
                vals.setdefault('active', False)
                vals.setdefault('sale_ok', False)
                vals.setdefault('purchase_ok', False)
                vals.setdefault('is_storable', False)
                # Ensure a sensible default type when not provided
                vals.setdefault('type', 'consu')
        # If not placeholder context, log suspicious creates that look like
        # inventory products created outside the expected flow.
        created_via_placeholder = bool(placeholder_context)
        if not created_via_placeholder:
            logger = logging.getLogger(__name__)
            for vals in vals_list:
                active = vals.get('active', True)
                is_storable = vals.get('is_storable', True)
                if active or is_storable:
                    logger.warning('Creating product.product without customer_need context: vals=%s; context=%s', vals, dict(self.env.context))
                    logger.warning('Callstack:\n%s', ''.join(traceback.format_stack()))
        return super(ProductProduct, self).create(vals_list)
