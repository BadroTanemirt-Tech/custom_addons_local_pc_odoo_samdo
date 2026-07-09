from odoo import models, api
from odoo.osv import expression

class PrefixOnlyMany2ManyMixin(models.AbstractModel):
    _name = 'prefix.only.m2m.mixin'
    _description = 'Strict Prefix Only Search for Many2many'

    def _prefix_search_field(self):
        return 'name'

    @api.model
    def _search_display_name(self, operator, value):
        """Force prefix search when searching on display_name"""
        if operator in ('ilike', 'like', '=ilike', '=like') and value:
            token = value.strip().split()[0]
            if token:
                field = self._prefix_search_field()
                return [(field, '=ilike', f'{token}%')]
        return super()._search_display_name(operator, value)

    @api.model
    @api.readonly
    def name_search(self, name='', args=None, operator='ilike', limit=100) -> list[tuple[int, str]]:
        """Force prefix search for dropdown suggestions"""
        if name and operator in ('ilike', 'like', '=ilike', '=like'):
            token = name.strip().split()[0]
            if token:
                field = self._prefix_search_field()
                domain = expression.AND([[(field, '=ilike', f'{token}%')], args or []])
                records = self.search_fetch(domain, ['display_name'], limit=limit)
                return [(record.id, record.display_name) for record in records.sudo()]
        return super().name_search(name=name, args=args, operator=operator, limit=limit)

    # Keep search override for broader coverage
    @api.model
    def search(self, args, offset=0, limit=None, order=None, count=False):
        if not args:
            records = super().search(args, offset, limit, order)
            return len(records) if count else records

        field = self._prefix_search_field()
        new_args = []

        for leaf in args:
            if isinstance(leaf, (list, tuple)) and len(leaf) == 3:
                f, op, val = leaf
                if f == field and op in ('ilike', 'like', '=ilike', '=like') and isinstance(val, str):
                    token = val.strip().split()[0]
                    if token:
                        new_args.append((field, '=ilike', f'{token}%'))
                        continue
            new_args.append(leaf)

        records = super().search(new_args, offset=offset, limit=limit, order=order)
        return len(records) if count else records
