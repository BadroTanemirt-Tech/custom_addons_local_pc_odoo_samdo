# CRM Monthly PDF Report - Implementation Guide

## Module Architecture Overview

```
crm_monthly_pdf_report/
├── __init__.py                          # Module initialization
├── __manifest__.py                      # Module metadata & dependencies
├── README.md                            # Documentation
├── models/
│   ├── __init__.py
│   └── monthly_report_template.py       # AbstractModel (data gathering engine)
├── reports/
│   ├── __init__.py
│   └── crm_monthly_report.xml           # QWeb PDF template
├── views/
│   ├── report_menu.xml                  # Menu items
│   └── crm_actions.xml                  # Server actions & buttons
├── static/
│   └── src/
│       └── js/
│           └── crm_report_button.js     # OWL 2.0 UI patches (optional)
```

## Complete File Breakdown

### 1. `__manifest__.py` - Module Configuration
- Defines module name, version, and dependencies
- Lists data files to load (XML files with reports, menus, views)
- Configures JavaScript assets for OWL 2.0 components
- Sets module type and install behavior

### 2. `models/monthly_report_template.py` - Data Model
**Class**: `CRMMonthlyReportTemplate(models.AbstractModel)`

**Main Method**: `_get_report_values(docids, data=None)`
- Entry point called by QWeb PDF engine
- Fetches current month and previous month data
- Returns complete dictionary with all statistics

**Helper Methods**:
- `_get_contact_overall()`: Contact statistics and lead sources
- `_get_brand_inquiries()`: Opportunities grouped by vehicle brands
- `_get_overall_opportunity()`: Country sources and part natures
- `_get_opportunity_stages()`: Pipeline stage distribution
- `_get_waiting_for_response()`: Opportunities awaiting response by SP
- `_get_lost_opportunities()`: Lost opportunities with reasons (Perdu stage)
- `_get_sales_data()`: Financial metrics and conversions
- `_get_brand_performance()`: Sales and conversion per brand
- `_get_salesperson_performance()`: Metrics per salesperson

### 3. `reports/crm_monthly_report.xml` - QWeb PDF Template
**Template ID**: `report_crm_monthly_pdf_report.monthly_report_template`

**Structure**:
- Uses `@web.html_container` and `@web.internal_layout` for PDF rendering
- Multi-page layout with page breaks using `<div class="page">`
- 13 pages total with different report sections
- Dynamic table generation using `<t t-foreach>` loops
- Conditional formatting for positive/negative changes

**Key Features**:
- Header styling with top border and company branding
- Responsive tables with proper alignment
- Color-coded data (green for positive, red for negative trends)
- Month-over-month comparison with percentage changes
- Professional typography and spacing

**Report Action**: Registered `ir.actions.report` for PDF generation

### 4. `views/report_menu.xml` - Menu & Actions
**Menu Item**: 
- Path: CRM → Monthly CRM Report
- Direct access to PDF generation

**Server Actions**:
- Binding model: `crm.lead`
- Type: action (allows manual button click)
- Calls report action when executed

### 5. `views/crm_actions.xml` - Additional UI Actions
**View Override**: 
- Extends CRM opportunity tree view
- Adds "Download Monthly Report" button to header
- Accessible from list and form views

**Server Action** (`action_monthly_pdf_report`):
- Triggered when button clicked
- Executes code to call report action
- Returns PDF download

### 6. `static/src/js/crm_report_button.js` - OWL 2.0 Components
**Patches**:
- `PivotController.prototype`: Adds button to pivot views
- `GraphController.prototype`: Adds button to graph/chart views

**Features**:
- Intercepts controller setup
- Injects custom button into control panel
- Handles PDF download on click
- Error handling with notifications

## Data Flow & Execution Path

### User Generates Report:
```
1. User clicks "Monthly CRM Report" menu or button
   ↓
2. Request routed to ir.actions.report (crm_monthly_pdf_report.monthly_report_template)
   ↓
3. Odoo calls _get_report_values() in monthly_report_template.py
   ↓
4. Python gathers all data:
   - Queries CRM opportunities for current month
   - Queries lost opportunities (stage='Perdu')
   - Queries sale orders for financial data
   - Groups and calculates statistics
   - Returns data dictionary
   ↓
5. QWeb engine renders crm_monthly_report.xml template
   - Loops through data
   - Generates tables, charts references
   - Applies styling and formatting
   ↓
6. PDF generated and sent to browser
   ↓
7. Browser downloads PDF file
```

## Key Business Logic

### Lost Opportunity Identification
```python
# NOT using standard Odoo archive
opportunity.active = False  # ❌ Wrong

# Using custom "Perdu" stage
opportunity.stage_id.name = 'Perdu'  # ✅ Correct
```

### Financial Calculations
```python
expected_revenue = sum(opp.expected_revenue for opp in opportunities)
expected_costs = expected_revenue * 0.6  # Estimated 60% cost ratio
possible_profit = expected_revenue - expected_costs

# Conversion Rates
inquiry_to_order = (orders_count / opportunities_count) * 100
revenue_to_sales = (actual_sales / expected_revenue) * 100
profit_conversion = (actual_profit / possible_profit) * 100
```

### Date Range Logic
```python
# Current month (first day to last day)
today = fields.Date.today()
first_day = today.replace(day=1)
# Calculate last_day based on current month

# Previous month (for comparison)
prev_first = first_day - timedelta(days=1)
prev_first = prev_first.replace(day=1)
# Calculate prev_last
```

## Customization Points

### 1. Add New Report Section
**File**: `models/monthly_report_template.py`

```python
def _get_custom_metric(self, date_from, date_to):
    """Get custom data"""
    # Query data from models
    custom_data = self.env['model_name'].search([...])
    
    # Process and return
    return {
        'metric1': value1,
        'metric2': value2,
    }

# In _get_report_values, add:
report_data['custom_metric'] = self._get_custom_metric(...)
```

**File**: `reports/crm_monthly_report.xml`

```xml
<div class="page">
    <h1>Custom Section Title</h1>
    <table>
        <tr t-foreach="doc['custom_metric']['items']" t-as="item">
            <td><t t-esc="item['name']"/></td>
        </tr>
    </table>
</div>
```

### 2. Change Color Scheme
**Find in QWeb**: Hex color codes
- `#E74C3C` - Red accent
- `#003DA5` - Blue headers
- `#CC0000` - Dark red

Replace with your brand colors

### 3. Add Custom Fields to Display
**Requirement**: Custom field must exist on crm.lead

**Example**: Adding `custom_field`
```python
for opp in opportunities:
    custom_value = opp.custom_field  # Must exist
    # Use in report
```

## Common Issues & Solutions

### Issue: "Module not found"
**Solution**: 
```bash
# Ensure module is in correct path
ls /path/to/odoo-18.0/custom_addons/crm_monthly_pdf_report/

# Update modules list in Odoo
# Go to Settings → Technical → Modules → Update Modules List
```

### Issue: "Report not rendering"
**Check**:
1. AbstractModel _name matches report template name
2. XML report ID matches action report_name
3. All data methods return proper structures

### Issue: "Missing data in tables"
**Check**:
1. Custom fields exist (vehicle_brand_id, etc.)
2. Data exists for date range
3. Lost opportunities have 'Perdu' stage (not archived)

### Issue: "Styling not applied in PDF"
**Note**: Some CSS doesn't render in PDF. Use:
- Inline styles (style="...")
- Basic HTML/CSS (no Bootstrap)
- Limit to: colors, padding, borders, text-align

## Testing the Module

### Manual Testing Steps:
1. Install module in Odoo
2. Create test CRM opportunities with:
   - Vehicle brands (e.g., MG, GAC)
   - Vehicle models
   - Lead sources
   - Expected revenues
3. Create related sales orders
4. Mark some as "Perdu" stage (lost)
5. Click "Monthly CRM Report" button
6. Verify PDF generates with correct data

### Verification Checklist:
- [ ] Report loads without errors
- [ ] All sections populate with data
- [ ] Page breaks appear correctly
- [ ] Tables format properly
- [ ] Month-over-month percentages calculate
- [ ] Lost reasons appear for Perdu opportunities
- [ ] Salesperson metrics are accurate
- [ ] Financial calculations are correct

## Performance Optimization

### For Large Datasets (1000+ opportunities):
1. Add indexes on frequently queried fields:
   ```sql
   CREATE INDEX idx_crm_lead_stage ON crm_lead(stage_id);
   CREATE INDEX idx_crm_lead_date ON crm_lead(create_date);
   CREATE INDEX idx_sale_order_date ON sale_order(date_order);
   ```

2. Consider caching report data:
   ```python
   from odoo.tools import cached_property
   
   @cached_property
   def _get_brands(self):
       # Expensive query cached for session
       return self.env['vehicle.brand'].search([])
   ```

3. Limit data in QWeb pagination:
   ```xml
   <t t-foreach="doc['brands'][:20]" t-as="brand">
       <!-- Only show top 20 brands -->
   </t>
   ```

## Security & Access Control

### User Permissions Required:
- `crm.group_use_lead`: Basic CRM access
- `crm.group_use_opportunity`: View opportunities
- Sales module access for financial data

### Data Filtering:
- Users only see their own opportunities (if not manager)
- Lost reason data only visible to managers
- Financial data respects company access

## Module Dependencies Graph

```
crm_monthly_pdf_report
├─ crm (CRM data)
├─ sale (Sales orders for financials)
└─ web (UI framework)
```

## Files Size Reference

Expected sizes (for reference):
- `monthly_report_template.py`: ~15 KB (450+ lines)
- `crm_monthly_report.xml`: ~30 KB (900+ lines)
- `crm_report_button.js`: ~2 KB (70 lines)
- Total module: ~50 KB

## Deployment Checklist

Before going live:

- [ ] Module installed and tested
- [ ] All custom fields created and populated
- [ ] "Perdu" stage exists in CRM
- [ ] Sample report generated successfully
- [ ] User permissions configured
- [ ] Database backed up
- [ ] Performance tested with production data
- [ ] Styling verified in production environment
- [ ] Documentation provided to team
- [ ] Training completed for users

## Future Enhancements

Possible improvements:

1. **Email Scheduling**: Auto-send report weekly/monthly
2. **Custom Date Range**: Allow users to select report period
3. **Filtering Options**: Filter by salesperson, brand, etc.
4. **Drill-down Reports**: Click brand to see detailed records
5. **Comparison Charts**: Visual month-over-month trends
6. **Export Options**: Excel, CSV in addition to PDF
7. **Translations**: Multi-language support
8. **Caching**: Store previous months for quick access

## Support & Maintenance

### Regular Maintenance Tasks:
- Monitor report generation time
- Archive old lost opportunities (after 6 months)
- Update lead sources as needed
- Review and adjust cost ratio if needed

### Update Compatibility:
- Module built for Odoo 18.0
- May need adjustments for newer versions
- Backward compatibility not guaranteed
