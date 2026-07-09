from odoo import models, api, _
import logging

_logger = logging.getLogger(__name__)


class CRMLead(models.Model):
    _inherit = 'crm.lead'

    def write(self, vals):
        old_stage_ids = {lead.id: lead.stage_id.id for lead in self}
        result = super().write(vals)
        if 'stage_id' in vals:
            for lead in self:
                old_stage_id = old_stage_ids.get(lead.id)
                if lead.stage_id and lead.stage_id.name and str(lead.stage_id.name).strip().lower() == 'won' and lead.stage_id.id != old_stage_id:
                    try:
                        lead._create_products_from_on_hold()
                    except Exception:
                        _logger.exception('Failed to create products from Product On Hold for lead %s', lead.id)
        return result

    def _create_products_from_on_hold(self):
        for lead in self:
            poh_records = self.env['product.on.hold'].search([('lead_id', '=', lead.id), ('status', '=', 'on_hold')])
            if not poh_records:
                continue

            uom_id = False
            try:
                uom = self.env.ref('uom.product_uom_unit')
                uom_id = uom.id if uom else False
            except Exception:
                uom_id = False

            for poh in poh_records:
                try:
                    odoo_type = 'consu' if poh.product_type == 'goods' else (poh.product_type or 'consu')
                    tmpl_vals = {
                        'name': poh.product_name or poh.epc_name or poh.reference or _('New Product'),
                        'list_price': poh.price or 0.0,
                        'standard_price': poh.cost or 0.0,
                        'type': odoo_type,
                        'is_storable': odoo_type != 'service',
                        'uom_id': uom_id,
                        'epc': poh.epc_name,
                    }
                    clean_vals = {k: v for k, v in tmpl_vals.items() if v is not False}
                    tmpl = self.env['product.template'].create(clean_vals)
                    if tmpl.product_variant_ids:
                        try:
                            tmpl.product_variant_ids[0].write({'default_code': poh.reference})
                        except Exception:
                            _logger.exception('Failed to set default_code for template %s', tmpl.id)
                    poh.write({'product_tmpl_id': tmpl.id, 'status': 'done'})
                except Exception:
                    _logger.exception('Failed creating product for Product On Hold %s', poh.id)

    def action_send_proposal(self):
        self.ensure_one()
        result = super(CRMLead, self).action_send_proposal()
        try:
            self._create_products_from_on_hold()
        except Exception:
            _logger.exception('Failed to create products from Product On Hold for lead %s during Send Proposal', self.id)
        return result
