import base64
import io
import logging

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

try:
    import xlsxwriter
except ImportError:  # pragma: no cover
    xlsxwriter = None

_logger = logging.getLogger(__name__)

EXPORT_COLUMN_CONFIG = [
    {'field': 'car', 'label': 'Car', 'description': 'Selected customer car', 'default': True},
    {'field': 'car_brand', 'label': 'Car Brand', 'description': 'Brand of the linked car', 'default': False},
    {'field': 'car_model', 'label': 'Car Model', 'description': 'Model of the linked car', 'default': False},
    {'field': 'car_year', 'label': 'Car Year', 'description': 'Manufacturing year', 'default': False},
    {'field': 'car_vin', 'label': 'VIN/Chassis', 'description': 'Car VIN/Chassis number', 'default': False},
    {'field': 'spare_name', 'label': 'Spare Name', 'description': 'Requested spare part name', 'default': True},
    {'field': 'epc', 'label': 'EPC', 'description': 'EPC reference', 'default': True},
    {'field': 'reference', 'label': 'Reference', 'description': 'Customer reference', 'default': True},
    {'field': 'quantity', 'label': 'Quantity', 'description': 'Requested quantity', 'default': False},
    {'field': 'cost', 'label': 'Cost', 'description': 'Cost per unit', 'default': False},
    {'field': 'price', 'label': 'Price', 'description': 'Price per unit', 'default': False},
    {'field': 'nature', 'label': 'Nature of the Part', 'description': 'Nature of part', 'default': False},
    {'field': 'proposed_price', 'label': 'Proposed Price', 'description': 'Proposed selling price', 'default': False},
    #{'field': 'supplier', 'label': 'Supplier', 'description': 'Supplier text', 'default': False},
    {'field': 'vendor', 'label': 'Vendor', 'description': 'Selected vendor/company', 'default': True},
    {'field': 'description', 'label': 'Description', 'description': 'Additional notes', 'default': False},
    {'field': 'last_update', 'label': 'Last Update', 'description': 'Last modification date', 'default': False},
]


class CustomerNeedsDownloadWizard(models.TransientModel):
    _name = 'crm.customer.needs.download.wizard'
    _description = 'Download Customer Needs Wizard'

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True, readonly=True)
    selected_line_ids = fields.Many2many(
        'customer.need.line',
        'crm_customer_need_export_rel',
        'wizard_id',
        'line_id',
        string='Customer Needs',
        help='Select which customer need rows to include in the export.'
    )
    column_line_ids = fields.One2many(
        'crm.customer.needs.download.column.line',
        'wizard_id',
        string='Columns'
    )
    file_name = fields.Char(string='File Name')

    customer_needs_text = fields.Text(string='Customer Needs Text', compute='_compute_customer_needs_text')

    @api.depends('selected_line_ids', 'lead_id')
    def _compute_customer_needs_text(self):
        for wizard in self:
            lines = []
            #lines.append(f"*Opportunity:* {wizard.lead_id.name or ''}")
            
            cars = list(set(wizard.selected_line_ids.mapped('car_id')))
            if len(cars) == 1 and cars[0]:
                car = cars[0]
                brand = car.brand_id.name if car.brand_id else ''
                model = car.model_id.name if car.model_id else ''
                year = car.year or ''
                lines.append(f"*Car:* {brand} {model} {year}".strip())
                if car.vin:
                    lines.append(f"*VIN:* {car.vin}")
            
            lines.append("")
            lines.append("*Requested Parts:*")
            
            sorted_lines = wizard.selected_line_ids.sorted(key=lambda r: r.sequence)
            for idx, line in enumerate(sorted_lines, 1):
                
                spare_name = line.spare_name_id.name if line.spare_name_id else ""
                epc = line.epc if line.epc else ""
                
                if spare_name and epc:
                    desc = f"{spare_name} (EPC: {epc})"
                elif spare_name:
                    desc = spare_name
                elif epc:
                    desc = f"EPC: {epc}"
                else:
                    desc = "N/A"
                
                ref_text = line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else '')
                ref = f" (Ref: {ref_text})" if ref_text else ""
                
                qty = f"{line.quantity:g}" # Formats '2.0' as '2'
                
                if len(cars) > 1 and line.car_id:
                    car_info = f" [{line.car_id.brand_id.name or ''} {line.car_id.model_id.name or ''}]"
                else:
                    car_info = ""
                    
                lines.append(f"{idx}. {desc}{ref}{car_info} - Qty: {qty}")
                
            wizard.customer_needs_text = "\n".join(lines)

    @api.model
    def _localize_columns(self):
        return [
            {
                **column,
                'label': _(column['label']),
                'description': _(column['description']),
            }
            for column in EXPORT_COLUMN_CONFIG
        ]

    @api.model
    def _prepare_default_column_commands(self):
        commands = []
        for index, column in enumerate(self._localize_columns(), start=1):
            commands.append((0, 0, {
                'field_name': column['field'],
                'label': column['label'],
                'description': column['description'],
                'is_selected': column['default'],
                'sequence': index,
            }))
        return commands

    @api.model
    def _build_default_filename(self, lead):
        lead_name = lead.display_name or _('Customer Needs')
        sanitized = lead_name.replace('/', '-').replace('\\', '-')
        return _('%s - Customer Needs.xlsx') % sanitized

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            lead_id = vals.get('lead_id') or self.env.context.get('default_lead_id')
            lead = self.env['crm.lead'].browse(lead_id) if lead_id else self.env['crm.lead']

            if lead and not vals.get('selected_line_ids'):
                vals['selected_line_ids'] = [(6, 0, lead.customer_need_line_ids.ids)]

            if not vals.get('column_line_ids'):
                vals['column_line_ids'] = self._prepare_default_column_commands()

            if lead and not vals.get('file_name'):
                vals['file_name'] = self._build_default_filename(lead)

        return super().create(vals_list)

    def _get_sorted_lines(self):
        self.ensure_one()
        return self.selected_line_ids.sorted(lambda l: (l.sequence, l.id))

    def _get_enabled_columns(self):
        self.ensure_one()
        return self.column_line_ids.filtered('is_selected').sorted(lambda c: (c.sequence, c.id))

    def _get_column_value(self, line, field_name):
        if field_name == 'car':
            return line.car_id.display_name or ''
        if field_name == 'car_brand':
            return line.car_brand_name or (line.car_id.brand_id.name if line.car_id and line.car_id.brand_id else '')
        if field_name == 'car_model':
            return line.car_model_name or (line.car_id.model_id.name if line.car_id and line.car_id.model_id else '')
        if field_name == 'car_year':
            return line.car_id.year or ''
        if field_name == 'car_vin':
            return line.car_id.vin or ''
        if field_name == 'spare_name':
            return line.spare_name_id.display_name or line.spare_name_id.name or ''
        if field_name == 'epc':
            return line.epc or ''
        if field_name == 'reference':
            return line._get_reference_string() if hasattr(line, '_get_reference_string') else (line.reference.display_name if line.reference else '')
        if field_name == 'quantity':
            return line.quantity or 0.0
        if field_name == 'cost':
            return line.cost or 0.0
        if field_name == 'price':
            return line.price or 0.0
        if field_name == 'nature':
            return line.nature_of_the_part or ''
        if field_name == 'proposed_price':
            return line.proposed_price or 0.0
        #{if field_name == 'supplier':
        #    return line.supplier or ''
        #}
        if field_name == 'vendor':
            return line.vendor_company_id.complete_name if line.vendor_company_id else (line.supplier or '')
        if field_name == 'description':
            return line.description or ''
        if field_name == 'last_update':
            if line.last_update:
                return fields.Datetime.context_timestamp(self, line.last_update).strftime('%Y-%m-%d %H:%M:%S')
            return ''
        return ''

    @api.constrains('selected_line_ids', 'lead_id')
    def _check_selected_lines(self):
        for wizard in self:
            if wizard.lead_id and wizard.selected_line_ids:
                invalid_lines = wizard.selected_line_ids.filtered(lambda l: l.lead_id != wizard.lead_id)
                if invalid_lines:
                    raise ValidationError(_('All selected customer needs must belong to the current opportunity.'))

    def action_download(self):
        self.ensure_one()

        if not self.selected_line_ids:
            raise UserError(_('Please select at least one customer need line to export.'))

        enabled_columns = self._get_enabled_columns()
        if not enabled_columns:
            raise UserError(_('Please select at least one column to include in the export.'))

        if not xlsxwriter:
            raise UserError(_('The python library xlsxwriter is required to export Excel files.'))

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet(_('Customer Needs'))

        header_format = workbook.add_format({
            'bold': True,
            'bg_color': '#F1F3F5',
            'border': 1,
        })

        for column_index, column in enumerate(enabled_columns):
            worksheet.write(0, column_index, column.label, header_format)

        row = 1
        for line in self._get_sorted_lines():
            for column_index, column in enumerate(enabled_columns):
                value = self._get_column_value(line, column.field_name)
                worksheet.write(row, column_index, value)
            row += 1

        workbook.close()
        output.seek(0)
        data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': self.file_name or self._build_default_filename(self.lead_id),
            'datas': data,
            'res_model': 'crm.lead',
            'res_id': self.lead_id.id,
            'type': 'binary',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        _logger.info("Generated Customer Needs export for lead %s (%s)", self.lead_id.name, self.lead_id.id)

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }


class CustomerNeedsDownloadColumnLine(models.TransientModel):
    _name = 'crm.customer.needs.download.column.line'
    _description = 'Customer Needs Export Column'
    _order = 'sequence, id'

    wizard_id = fields.Many2one('crm.customer.needs.download.wizard', required=True, ondelete='cascade')
    field_name = fields.Selection(selection='_selection_field_name', string='Technical Field', required=True, readonly=True)
    label = fields.Char(string='Column', required=True, readonly=True)
    description = fields.Char(string='Description', readonly=True)
    is_selected = fields.Boolean(string='Include', default=False)
    sequence = fields.Integer(default=0)

    @api.model
    def _selection_field_name(self):
        return [(column['field'], column['label']) for column in EXPORT_COLUMN_CONFIG]

