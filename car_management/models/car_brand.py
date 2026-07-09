import base64
import os
import re
from functools import lru_cache

from odoo import models, fields, api
from odoo.exceptions import AccessError
from odoo.tools.misc import file_path


_LOGO_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')


def _normalize_brand_key(name: str) -> str:
    if not name:
        return ''
    # Keep it deterministic and tolerant:
    # - trim
    # - lowercase
    # - remove spaces, underscores, dashes, dots
    # - keep only alnum (so "EV HOUSE", "EV-HOUSE", "EV_HOUSE" all match)
    s = (name or '').strip().lower()
    s = re.sub(r'[\s_\-\.]+', '', s)
    s = re.sub(r'[^a-z0-9]+', '', s)
    return s


@lru_cache(maxsize=1)
def _static_logo_index() -> dict:
    """
    Build an index of available static logos once.
    key: normalized brand key
    value: absolute file path
    """
    try:
        static_dir = file_path('car_management/static/img')
    except Exception:
        return {}

    if not static_dir or not os.path.isdir(static_dir):
        return {}

    index: dict[str, str] = {}
    try:
        for fname in os.listdir(static_dir):
            lower = fname.lower()
            if not lower.endswith(_LOGO_EXTENSIONS):
                continue
            stem, _ext = os.path.splitext(fname)
            key = _normalize_brand_key(stem)
            if key and key not in index:
                index[key] = os.path.join(static_dir, fname)
    except Exception:
        return {}

    return index


@lru_cache(maxsize=256)
def _read_logo_b64(path: str) -> bytes | bool:
    if not path:
        return False
    try:
        with open(path, 'rb') as f:
            return base64.b64encode(f.read())
    except Exception:
        return False

class CarBrand(models.Model):
    _name = 'car.brand'
    _description = 'Car Brand'
    _rec_name = 'name'
    _order = 'name'
    name = fields.Char(string='Brand Name', required=True)
    code = fields.Char(string='Brand Code')
    description = fields.Text(string='Description')
    logo = fields.Image(string='Logo', max_width=256, max_height=256)
    logo_display = fields.Image(
        string='Logo (Display)',
        compute='_compute_logo_display',
        store=False,
    )
    import_brand_id = fields.Boolean(default=False)
    active = fields.Boolean(default=True)


    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group('car_management.group_car_management_manager'):
            raise AccessError("Only users with the 'Car Management Manager' role can create car brands.")
        records = super(CarBrand, self).create(vals_list)
        records._assign_logo_from_static_if_missing()
        return records

    def write(self, vals):
        res = super(CarBrand, self).write(vals)
        if 'name' in vals or 'logo' not in vals:
            self._assign_logo_from_static_if_missing()
        return res

    def _assign_logo_from_static_if_missing(self):
        for brand in self:
            if brand.logo:
                continue
            logo_data = brand._get_logo_data_from_static(brand.name)
            if logo_data:
                brand.logo = logo_data

    @api.depends('name', 'logo')
    def _compute_logo_display(self):
        for brand in self:
            brand.logo_display = brand.logo or brand._get_logo_data_from_static(brand.name) or False

    @api.model
    def _get_logo_data_from_static(self, brand_name):
        key = _normalize_brand_key(brand_name or '')
        if not key:
            return False
        path = _static_logo_index().get(key)
        return _read_logo_b64(path)

    @api.model
    def _get_static_logo_path(self, brand_name):
        key = _normalize_brand_key(brand_name or '')
        if not key:
            return False
        return _static_logo_index().get(key) or False