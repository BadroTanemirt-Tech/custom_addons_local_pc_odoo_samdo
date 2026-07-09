from odoo import models, fields, api, Command

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    compatible_product_ids = fields.Many2many(
        'product.product',
        string='Compatible Products',
        compute='_compute_compatible_products',
        help="Technical field to hold compatible products based on the selected cars."
    )

    @api.depends('selected_customer_car_id')
    def _compute_compatible_products(self):
        for order in self:
            # Si aucune voiture n'est sélectionnée, on vide la liste
            if not order.selected_customer_car_id:
                order.compatible_product_ids = [Command.clear()]
                continue

            # On utilise un set pour accumuler les produits sans doublons
            product_template_ids = set()

            # ON BOUCLE sur les voitures car c'est maintenant un Many2many
            for car in order.selected_customer_car_id:
                if car.brand_id and car.model_id:
                    search_domain = [
                        ('brand_id', '=', car.brand_id.id),
                        ('model_id', '=', car.model_id.id),
                    ]
                    if car.engine_id:
                        search_domain.append(('engine_id', '=', car.engine_id.id))
                    
                    compatible_lines = self.env['product.compatibility'].search(search_domain)
                    product_template_ids.update(compatible_lines.mapped('product_template_id').ids)

            # On recherche les variantes finales
            if product_template_ids:
                compatible_products = self.env['product.product'].search([
                    ('product_tmpl_id', 'in', list(product_template_ids))
                ])
                order.compatible_product_ids = [Command.set(compatible_products.ids)]
            else:
                order.compatible_product_ids = [Command.clear()]