# Quick Start Guide - CRM Monthly PDF Report

## ⚡ 5-Minute Setup

### 1. Module Already Placed
The module is already in: `custom_addons/crm_monthly_pdf_report/`

### 2. Install in Odoo
1. **Restart Odoo** (if needed)
2. Go to **Apps**
3. Click **Update Apps List** (top-right corner)
4. Search for **"CRM Monthly"**
5. Click **Install**

### 3. Generate Your First Report

**Option A - Via Menu**:
- CRM → Monthly CRM Report

**Option B - Via Button**:
- CRM → Opportunities
- Click **"📊 Download Monthly Report"** button
- PDF downloads automatically

**Option C - Via Action**:
- CRM → Opportunities
- Select any opportunity
- Click **"📊 Download Monthly Report"** button

## 📋 Pre-Requirements Check

Before generating report, ensure:

```
✓ CRM module installed
✓ At least some CRM opportunities exist
✓ Some opportunities in current month
```

If data missing:
1. Create test CRM leads/opportunities
2. Ensure they have stages assigned
3. Create some sale orders for financials

## 📊 What You Get

The report includes:

| Page | Content |
|------|---------|
| 1 | Title page |
| 2 | Contact statistics |
| 3 | Brand inquiries |
| 4 | Opportunity overview |
| 5 | Pipeline stages |
| 6 | Lost opportunities analysis |
| 7 | Sales & financial data |
| 8 | Revenue projections |
| 9 | Sales by brand |
| 10 | Brand conversion analysis |
| 11-12 | Salesperson performance |
| 13 | Thank you page |

## 🎯 Key Features

- **Automatic Data Aggregation**: All data calculated automatically
- **Month-over-Month Comparison**: Automatic comparison with previous month
- **Lost Opportunity Tracking**: Uses "Perdu" stage (custom business logic)
- **Financial Projections**: Revenue, costs, and profit calculations
- **Conversion Metrics**: Inquiry-to-sales conversion tracking
- **Salesperson Rankings**: Performance metrics per team member

## ⚙️ Configuration (Optional)

### Custom Fields (if needed)

If your system doesn't have these custom fields, create them:

1. Settings → Technical → Fields
2. Create new field on `crm.lead`:
   - `vehicle_brand_id`: Many2One to brand model
   - `vehicle_model_id`: Many2One to model model
   - `lost_reason`: Selection field
   - `part_nature`: Selection field

### Important Note on Lost Opportunities

**This system uses "Perdu" stage for lost opportunities**

To mark opportunity as lost:
1. Change opportunity stage to **"Perdu"**
2. (Optional) Set `lost_reason` field
3. Do NOT use archive/deactivate

## 🔍 Verify Installation

### Check Module is Installed:
1. Settings → Technical → Modules
2. Filter: name contains "CRM Monthly"
3. Status should be **Installed** (green)

### Check Menu Item:
1. Click **CRM** menu
2. Should see **"Monthly CRM Report"** option

### Generate Test Report:
1. CRM → Opportunities
2. Click **"📊 Download Monthly Report"**
3. PDF should download

## 🐛 Troubleshooting

### "Module not found"
```
→ Restart Odoo server
→ Go to Apps → Update Apps List
→ Search again for "CRM Monthly"
```

### "Report not generating"
```
→ Check CRM module is installed
→ Verify you have opportunities in current month
→ Check browser console for errors (F12)
```

### "Missing data in report"
```
→ Create test CRM opportunities
→ Ensure they have stage assigned
→ Create some sale orders for financial data
→ Generate report again
```

## 📈 Next Steps

1. **Review Report**: Check if data looks correct
2. **Verify Metrics**: Confirm financial calculations
3. **Check Styling**: Ensure PDF layout is acceptable
4. **Customize if Needed**: Modify colors, add sections (see IMPLEMENTATION_GUIDE.md)
5. **Share with Team**: Export and distribute monthly reports

## 📚 Documentation Files

| File | Purpose |
|------|---------|
| `README.md` | Complete feature documentation |
| `IMPLEMENTATION_GUIDE.md` | Technical architecture & customization |
| `QUICK_START.md` | This file - quick setup |

## 🚀 Production Deployment

When ready for production:

1. **Backup Database**
   ```bash
   pg_dump database_name > backup.sql
   ```

2. **Test with Real Data**
   - Generate report with actual opportunities
   - Verify all metrics are accurate
   - Check financial calculations

3. **Configure Access Control**
   - Settings → Users & Companies
   - Grant CRM access to relevant users
   - Test report access for each user level

4. **Schedule Regular Exports**
   - Run report monthly
   - Archive PDFs for audit trail
   - Use for management reporting

## 💡 Pro Tips

### Tip 1: Create Better Reports
Add more data to your CRM:
- Vehicle brand and model
- Lead sources
- Lost reasons
- Part types

### Tip 2: Track Performance
- Generate report same day each month
- Compare with previous month
- Identify trends and patterns

### Tip 3: Customize Styling
- Edit `reports/crm_monthly_report.xml`
- Change colors to match branding
- Adjust table sizes and fonts

### Tip 4: Schedule Exports
- Create monthly reminder
- Generate report automatically
- Share with stakeholders

## 📞 Support

For issues, check:
1. README.md - Feature details
2. IMPLEMENTATION_GUIDE.md - Technical help
3. Check Odoo logs: `tail -f /var/log/odoo/odoo-server.log`

## ✅ Verification Checklist

- [ ] Module installed (Apps → Shows as Installed)
- [ ] CRM menu shows "Monthly CRM Report"
- [ ] Generate test report successfully
- [ ] PDF opens without errors
- [ ] Report shows data for current month
- [ ] Tables and styling look good
- [ ] Financial calculations appear correct
- [ ] Ready for production use

---

**You're all set!** 🎉

Your CRM Monthly PDF Report module is ready to use.

Start generating reports: **CRM → Monthly CRM Report**

Need help? See README.md and IMPLEMENTATION_GUIDE.md
