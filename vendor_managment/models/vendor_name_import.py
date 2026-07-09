from odoo import models, api
import logging

_logger = logging.getLogger(__name__)

class VendorNameImport(models.Model):
    _inherit = 'vendor.list.names'
    
    @api.model
    def load(self, fields, data):
        """Import method that handles updates for existing sequences and creates new records."""
        _logger.info(f"Starting import with fields: {fields} and {len(data)} rows")
        if 'sequence' in fields:
            sequence_index = fields.index('sequence')
            data_to_create = []
            updated_sequences = []
            ids_to_return = []
            for row in data:
                sequence_val = row[sequence_index]
                if sequence_val and str(sequence_val).strip():
                    try:
                        sequence = int(float(sequence_val))
                        vendor = self.search([('sequence', '=', sequence)], limit=1)                        
                        if vendor:
                            vals = {fields[i]: row[i] for i in range(len(fields)) if fields[i] != 'id'}
                            vendor.write(vals)
                            updated_sequences.append(sequence)
                            ids_to_return.append(vendor.id)
                        else:
                            data_to_create.append(row)
                    except (ValueError, TypeError):
                        data_to_create.append(row)
                else:
                    data_to_create.append(row)            
            if not data_to_create:
                return {'ids': ids_to_return, 'messages': []}
            else:
                data = data_to_create        
        try:
            if not data:
                return super().load(fields, data)            
            last_vendor = self.search([], order='sequence desc', limit=1)
            next_sequence = last_vendor.sequence + 1 if last_vendor else 1
            _logger.info(f"Starting sequence from: {next_sequence}")            
            if 'sequence' not in fields:
                fields.append('sequence')
                sequence_index = len(fields) - 1
            else:
                sequence_index = fields.index('sequence')            
            processed_data = []            
            for row_index, row in enumerate(data):
                try:
                    if not any(cell and str(cell).strip() for cell in row):
                        _logger.info(f"Skipping empty row {row_index}")
                        continue                    
                    cleaned_row = []
                    for value in row:
                        if value is None:
                            cleaned_value = ''
                        elif isinstance(value, str):
                            cleaned_value = value.strip()
                        else:
                            cleaned_value = str(value).strip() if value else ''
                        cleaned_row.append(cleaned_value)
                    name_index = fields.index('name') if 'name' in fields else -1
                    company_name_index = fields.index('company_name') if 'company_name' in fields else -1
                    original_name = cleaned_row[name_index] if name_index != -1 and len(cleaned_row) > name_index else ''
                    original_company = cleaned_row[company_name_index] if company_name_index != -1 and len(cleaned_row) > company_name_index else ''                    
                    _logger.info(f"Processing row {row_index}: name='{original_name}', company='{original_company}'")
                    if 'vendor_type' in fields:
                        vendor_type_index = fields.index('vendor_type')
                        if len(cleaned_row) > vendor_type_index:
                            vendor_type = cleaned_row[vendor_type_index]
                            if vendor_type and vendor_type.strip():
                                vendor_type = vendor_type.strip().lower()
                                if 'dealer' in vendor_type:
                                    cleaned_row[vendor_type_index] = 'dealer'
                                elif 'shop' in vendor_type:
                                    cleaned_row[vendor_type_index] = 'shops'
                                elif 'import' in vendor_type:
                                    cleaned_row[vendor_type_index] = 'import'
                    if len(cleaned_row) > sequence_index:
                        cleaned_row[sequence_index] = next_sequence
                    else:
                        cleaned_row.append(next_sequence)                    
                    next_sequence += 1                   
                    processed_data.append(cleaned_row)
                    _logger.info(f"✅ Processed vendor: company='{original_company}', vendor='{original_name}' with sequence {cleaned_row[sequence_index]}")                    
                except Exception as e:
                    _logger.error(f"❌ Error processing row {row_index}: {e}")
                    continue            
            _logger.info(f"✅ Successfully processed {len(processed_data)} out of {len(data)} rows")            
            if not processed_data:
                return {
                    'ids': [],
                    'messages': [{
                        'type': 'warning',
                        'message': 'No valid vendors to import after processing.',
                        'record': None
                    }]
                }            
            return super().load(fields, processed_data)                
        except Exception as e:
            _logger.error(f"❌ Import error: {str(e)}")
            return super().load(fields, data)
