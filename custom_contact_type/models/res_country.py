from odoo import models, api
from odoo.osv import expression

class ResCountry(models.Model):
    _inherit = 'res.country'

    def name_get(self):
        res = []
        for country in self:
            name = country.name
            if country.phone_code:
                name = f"{name} (+{country.phone_code})"
            res.append((country.id, name))
        return res

    @api.model
    def name_search(self, name='', args=None, operator='ilike', limit=100):
        if name and name.startswith('+'):
            try:
                phone_code = int(name.lstrip('+'))
                search_domain = [('phone_code', '=', phone_code)]
                if args:
                    search_domain = expression.AND([args, search_domain])
                
                countries = self.search(search_domain, limit=limit)
                if countries:
                    return countries.name_get()
            except ValueError:
                pass
        
        return super(ResCountry, self).name_search(name=name, args=args, operator=operator, limit=limit)