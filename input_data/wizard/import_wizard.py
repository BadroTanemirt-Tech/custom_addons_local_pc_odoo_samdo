from odoo import models, fields, api, _
from odoo.exceptions import UserError
import base64
import io
import csv

class SparePartsImportWizard(models.TransientModel):
    _name = 'spare.parts.import.wizard'
    _description = 'Import Spare Parts from CSV'

    file = fields.Binary(string='Upload File', required=True)
    filename = fields.Char(string='Filename')
    
    vendor_id = fields.Many2one('vendor.list.names', string='Vendor Name', required=True)
    file_type = fields.Selection([
        ('vendor_list', 'Vendor List'),
        ('request_response', 'Request Response')
    ], string='File Type', required=True, default='vendor_list')

    def action_import(self):
        if not self.file:
            raise UserError(_("Please upload a file first."))

        # Decode the file
        file_data = base64.b64decode(self.file)
        try:
            csv_string = file_data.decode('utf-8')
        except UnicodeDecodeError:
            csv_string = file_data.decode('ISO-8859-1') # Fallback for special characters
            
        csv_reader = csv.reader(io.StringIO(csv_string))
        rows = list(csv_reader)
        
        header_row_index = -1
        headers = []

        # 1. Smart Scan: Skip the messy titles at the top and find the real headers
        for i, row in enumerate(rows):
            row_upper = [str(cell).upper().strip() for cell in row]
            if 'PART NUMBER' in row_upper or 'REF' in row_upper:
                header_row_index = i
                headers = row_upper
                break

        if header_row_index == -1:
            raise UserError(_("Could not find a column named 'PART NUMBER' or 'REF' in your file."))

        # 2. Find column positions (if they exist in the file)
        def get_col_index(possible_names):
            for name in possible_names:
                if name in headers:
                    return headers.index(name)
            return -1

        ref_idx = get_col_index(['PART NUMBER', 'REF'])
        name_idx = get_col_index(['PART NAME', 'NAME'])
        price_idx = get_col_index(['PRICE', 'ORIGINAL']) 
        veh_brand_idx = get_col_index(['VEHICLE BRAND', 'CAR BRAND'])
        part_brand_idx = get_col_index(['BRAND', 'SPARE PART BRAND'])

        records_to_create = []

        # 3. Read the data rows
        for row in rows[header_row_index + 1:]:
            # Skip empty rows or rows without a Reference Number
            if not row or ref_idx >= len(row) or not str(row[ref_idx]).strip():
                continue
                
            # Extract data safely (leaving it blank if the column doesn't exist)
            ref_val = str(row[ref_idx]).strip()
            name_val = str(row[name_idx]).strip() if name_idx != -1 and name_idx < len(row) else ''
            veh_brand_val = str(row[veh_brand_idx]).strip() if veh_brand_idx != -1 and veh_brand_idx < len(row) else ''
            part_brand_val = str(row[part_brand_idx]).strip() if part_brand_idx != -1 and part_brand_idx < len(row) else ''
            
            # Safely extract price
            price_val = 0.0
            if price_idx != -1 and price_idx < len(row):
                try:
                    price_str = str(row[price_idx]).strip().replace(',', '')
                    price_val = float(price_str) if price_str else 0.0
                except ValueError:
                    price_val = 0.0

            records_to_create.append({
                'ref': ref_val,
                'name': name_val,
                'price': price_val,
                'vehicle_brand_char': veh_brand_val,
                'spare_part_brand_char': part_brand_val,
                'vendor_id': self.vendor_id.id,
                'file_type': self.file_type,
            })

        # 4. Save everything to the database
        if records_to_create:
            self.env['spare.parts.record'].create(records_to_create)

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Import Successful'),
                'message': _('Successfully imported %s spare parts.') % len(records_to_create),
                'type': 'success',
                'sticky': False,
            }
        }