from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo import _

class ProductCustomCategory(models.Model):
    _name = 'product.custom.category'
    _description = 'Custom Product Category'
    _order = 'complete_name'
    _parent_store = True
    _parent_name = "parent_id"
    
    name = fields.Char(string='Category Name', required=True, translate=True)
    parent_id = fields.Many2one(
        'product.custom.category',
        string='Parent Category',
        index=True,
        ondelete='cascade'
    )
    child_ids = fields.One2many(
        'product.custom.category',
        'parent_id',
        string='Child Categories'
    )
    parent_path = fields.Char(index=True)
    
    complete_name = fields.Char(
        string='Complete Name',
        compute='_compute_complete_name',
        recursive=True,  # إضافة هذا المعامل لحل التحذير
        store=True
    )
    
    product_count = fields.Integer(
        string='# Products',
        compute='_compute_product_count'
    )
    
    @api.depends('name', 'parent_id.complete_name')
    def _compute_complete_name(self):
        for category in self:
            if category.parent_id:
                category.complete_name = f"{category.parent_id.complete_name} / {category.name}"
            else:
                category.complete_name = category.name
    
    def _compute_product_count(self):
        for category in self:
            category.product_count = self.env['product.template'].search_count([
                ('custom_category_id', 'child_of', category.id)
            ])
    
    @api.constrains('parent_id')
    def _check_category_recursion(self):
        if not self._check_recursion():
            raise ValidationError(_('You cannot create recursive categories.'))
    
    def name_get(self):
        result = []
        for record in self:
            name = record.complete_name or record.name
            result.append((record.id, name))
        return result