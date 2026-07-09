# -*- coding: utf-8 -*-
import base64
import io
import re
from odoo import models, fields, api, _
from odoo.exceptions import UserError

try:
    import openpyxl
except ImportError:
    openpyxl = None

try:
    import xlsxwriter
except ImportError:
    xlsxwriter = None

class CRMCustomerNeedsImportWizard(models.TransientModel):
    _name = 'crm.customer.needs.import.wizard'
    _description = 'Import Customer Needs from Excel'

    lead_id = fields.Many2one('crm.lead', string='Opportunity', required=True)
    # Added partner_id to be used in XML domain directly
    partner_id = fields.Many2one(related='lead_id.partner_id', string='Customer')
    
    file = fields.Binary(string='Excel File')
    file_name = fields.Char(string='File Name')
    line_ids = fields.One2many('crm.customer.needs.import.wizard.line', 'wizard_id', string='Lines to Import')
    state = fields.Selection([('upload', 'Upload'), ('review', 'Review')], default='upload')

    IMPORT_TEMPLATE_HEADERS = [
        'Sequence',
        'Car Name',
        'Car Brand',
        'Car Model',
        'Chassis Number',
        'Spare Part Name',
        'Reference',
        'EPC',
        'Quantity',
        'Vendor',
        'Cost',
        'Price',
        'Nature of the Part',
    ]

    def _normalize_header(self, header):
        if header is None:
            return ''
        return str(header).strip().lower()

    def _build_import_column_map(self, sheet):
        headers = [self._normalize_header(cell) for cell in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))]
        header_field_map = {
            'sequence': 'sequence',
            'n': 'sequence',
            'car name': 'car_name',
            'car': 'car_name',
            'car brand': 'car_brand',
            'brand': 'car_brand',
            'car model': 'car_model',
            'model': 'car_model',
            'chassis number': 'car_vin',
            'vin': 'car_vin',
            'chassis': 'car_vin',
            'spare part name': 'spare_name',
            'spare name': 'spare_name',
            'reference': 'reference',
            'part number': 'reference',
            'epc': 'epc',
            'quantity': 'quantity',
            'qty': 'quantity',
            'vendor': 'vendor',
            'cost': 'cost',
            'price': 'price',
            'nature of the part': 'nature',
            'nature': 'nature',
        }
        column_positions = {}
        for index, header in enumerate(headers):
            if header in header_field_map:
                column_positions[header_field_map[header]] = index

        fallback_mapping = {
            'sequence': 0,
            'car_name': 1,
            'reference': 2,
            'spare_name': 3,
            'epc': 4,
            'quantity': 5,
            'vendor': 6,
            'cost': 7,
            'price': 8,
            'nature': 9,
        }
        if not any(col in column_positions for col in fallback_mapping):
            column_positions = fallback_mapping
        return column_positions

    def _get_row_value(self, row, column_positions, field_name):
        idx = column_positions.get(field_name)
        if idx is None or idx >= len(row):
            return None
        return row[idx]

    def _normalize_car_name(self, car_name):
        if not car_name:
            return ''
        name = str(car_name).strip()
        # Remove year or extra parenthesis content and normalize separators
        name = re.sub(r'\([^)]*\)', '', name)
        name = re.sub(r'[-–—]', ' ', name)
        return ' '.join(name.split())

    def _find_customer_car(self, car_name, car_brand, car_model, car_vin):
        if car_vin:
            vin = str(car_vin).strip().upper()
            car = self.env['customer.car'].search([
                ('partner_id', '=', self.partner_id.id),
                ('vin', '=', vin),
            ], limit=1)
            if car:
                return car.id

        if car_name:
            normalized_name = self._normalize_car_name(car_name)
            if normalized_name:
                car = self.env['customer.car'].search([
                    ('partner_id', '=', self.partner_id.id),
                    ('name', 'ilike', normalized_name),
                ], limit=1)
                if car:
                    return car.id

        if car_brand or car_model:
            domain = [('partner_id', '=', self.partner_id.id)]
            if car_brand:
                domain.append(('brand_id.name', 'ilike', str(car_brand).strip()))
            if car_model:
                domain.append(('model_id.name', 'ilike', str(car_model).strip()))
            car = self.env['customer.car'].search(domain, limit=1)
            if car:
                return car.id

        if car_name:
            tokens = [token for token in re.split(r'[\s\-]+', str(car_name).strip()) if token]
            for token in tokens[:3]:
                car = self.env['customer.car'].search([
                    ('partner_id', '=', self.partner_id.id),
                    ('name', 'ilike', token),
                ], limit=1)
                if car:
                    return car.id

        return False

    def action_download_sample_template(self):
        self.ensure_one()
        if not xlsxwriter:
            raise UserError(_('Please install the python library xlsxwriter to download the sample template.'))

        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        worksheet = workbook.add_worksheet(_('Customer Needs Import'))
        header_format = workbook.add_format({'bold': True, 'bg_color': '#F1F3F5', 'border': 1})

        for column_index, header in enumerate(self.IMPORT_TEMPLATE_HEADERS):
            worksheet.write(0, column_index, header, header_format)

        sample_row = [
            1,
            'Example Car',
            'Example Brand',
            'Example Model',
            'ABC123456789',
            'Example Spare',
            'REF001',
            'EPC123',
            1,
            'Example Vendor',
            0,
            0,
            'OEM',
        ]
        for column_index, value in enumerate(sample_row):
            worksheet.write(1, column_index, value)

        workbook.close()
        output.seek(0)
        data = base64.b64encode(output.read())

        attachment = self.env['ir.attachment'].create({
            'name': _('Customer Needs Import Template.xlsx'),
            'datas': data,
            'res_model': 'crm.customer.needs.import.wizard',
            'res_id': self.id,
            'type': 'binary',
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }

    def action_process_file(self):
        """ Read Excel file and prepare temporary lines for review """
        if not openpyxl:
            raise UserError(_("Please install 'openpyxl' library to import Excel files."))

        self.ensure_one()
        if not self.file:
            raise UserError(_("Please upload an Excel file before processing."))
        try:
            decoded_data = base64.b64decode(self.file)
            workbook = openpyxl.load_workbook(io.BytesIO(decoded_data), data_only=True)
            sheet = workbook.active
        except Exception as e:
            raise UserError(_("Invalid file format. Please upload a valid Excel file. Error: %s") % str(e))

        column_positions = self._build_import_column_map(sheet)
        import_lines = []
        for row in sheet.iter_rows(min_row=2, values_only=True):
            if not any(row):
                continue

            car_name = self._get_row_value(row, column_positions, 'car_name')
            car_brand = self._get_row_value(row, column_positions, 'car_brand')
            car_model = self._get_row_value(row, column_positions, 'car_model')
            car_vin = self._get_row_value(row, column_positions, 'car_vin')
            spare_name = self._get_row_value(row, column_positions, 'spare_name')
            reference = self._get_row_value(row, column_positions, 'reference')
            epc = self._get_row_value(row, column_positions, 'epc')
            quantity = self._get_row_value(row, column_positions, 'quantity')
            vendor_name = self._get_row_value(row, column_positions, 'vendor')
            cost = self._get_row_value(row, column_positions, 'cost')
            price = self._get_row_value(row, column_positions, 'price')
            nature_value = self._get_row_value(row, column_positions, 'nature')
            sequence = self._get_row_value(row, column_positions, 'sequence')

            car_id = self._find_customer_car(car_name, car_brand, car_model, car_vin)

            spare_id = False
            if spare_name:
                spare_id = self.env['spare.part.master.name.v2'].search([
                    ('name', '=', str(spare_name).strip())
                ], limit=1).id or False

            vendor_id = False
            if vendor_name:
                vendor_str = str(vendor_name).strip()
                vendor_record = self.env['vendor.list.names'].search([
                    '|', '|',
                    ('complete_name', '=ilike', vendor_str),
                    ('name', '=ilike', vendor_str),
                    ('company_name', '=ilike', vendor_str)
                ], limit=1)
                vendor_id = vendor_record.id if vendor_record else False

            nature_val = False
            if nature_value:
                selection_list = self.env['customer.need.line']._fields['nature_of_the_part'].selection
                for key, label in selection_list:
                    if str(nature_value).strip().lower() == str(label).lower():
                        nature_val = key
                        break

            try:
                quantity_value = float(quantity) if quantity not in (None, '') else 1.0
            except (TypeError, ValueError):
                quantity_value = 1.0
            try:
                cost_value = float(cost) if cost not in (None, '') else 0.0
            except (TypeError, ValueError):
                cost_value = 0.0
            try:
                price_value = float(price) if price not in (None, '') else 0.0
            except (TypeError, ValueError):
                price_value = 0.0

            import_lines.append((0, 0, {
                'sequence': sequence or 0,
                'car_id': car_id,
                'reference': str(reference).strip() if reference else False,
                'spare_name_id': spare_id,
                'epc': str(epc).strip() if epc else False,
                'quantity': quantity_value,
                'vendor_company_id': vendor_id,
                'cost': cost_value,
                'price': price_value,
                'nature_of_the_part': nature_val,
            }))

        self.write({
            'line_ids': [(5, 0, 0)] + import_lines,
            'state': 'review'
        })
        
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
        }

    def action_confirm_import(self):
        """ Create actual customer.need.line records from reviewed lines """
        self.ensure_one()
        if not self.line_ids:
            return

        final_vals = []
        for line in self.line_ids:
            missing_fields = []
            if not line.car_id:
                missing_fields.append('Car')
            if line.cost > 0 or line.price > 0:
                if not line.vendor_company_id:
                    missing_fields.append('Vendor')
                if not line.nature_of_the_part:
                    missing_fields.append('Nature')

            if missing_fields:
                fields_str = ', '.join(missing_fields)
                raise UserError(_("Row %s has missing selections. Please fill %s manually.") % (line.sequence, fields_str))

            reference_val = False
            if line.reference:
                if isinstance(line.reference, str) and ',' in line.reference:
                    model, record_id = line.reference.split(',', 1)
                    reference_val = (model.strip(), int(record_id.strip())) if record_id.strip().isdigit() else False
                elif hasattr(line.reference, '_name') and line.reference.id:
                    reference_val = (line.reference._name, line.reference.id)
                else:
                    reference_val = line.reference
            final_vals.append((0, 0, {
                'lead_id': self.lead_id.id,
                'sequence': line.sequence,
                'car_id': line.car_id.id,
                'reference': reference_val,
                'spare_name_id': line.spare_name_id.id if line.spare_name_id else False,
                'epc': line.epc,
                'quantity': line.quantity,
                'vendor_company_id': line.vendor_company_id.id if line.vendor_company_id else False,
                'cost': line.cost,
                'price': line.price,
                'nature_of_the_part': line.nature_of_the_part,
            }))

        self.lead_id.write({'customer_need_line_ids': final_vals})
        return {'type': 'ir.actions.act_window_close'}


class CRMCustomerNeedsImportWizardLine(models.TransientModel):
    _name = 'crm.customer.needs.import.wizard.line'
    _description = 'Temporary Lines for Review'

    wizard_id = fields.Many2one('crm.customer.needs.import.wizard')
    sequence = fields.Integer(string='N')
    car_id = fields.Many2one('customer.car', string='Car')
    reference = fields.Char(string='Part Number')
    # Fixed comodel to match your customer.need.line model
    spare_name_id = fields.Many2one('spare.part.master.name.v2', string='Spare Name')
    epc = fields.Char(string='EPC')
    quantity = fields.Float(string='QTY', default=1.0)
    vendor_company_id = fields.Many2one('vendor.list.names', string='Vendor')
    cost = fields.Float(string='Cost')
    price = fields.Float(string='Price')
    # Updated keys to match exactly your model fields
    nature_of_the_part = fields.Selection([
        ('org', 'ORG'),
        ('oem', 'OEM'),
        ('aftermarket', 'Aftermarket'),
        ('used_parts', 'Used Parts')
    ], string='Nature of the Part')