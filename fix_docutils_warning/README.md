# Fix Docutils Deprecation Warning

## الوصف
هذه الوحدة تقوم بإصلاح تحذير DeprecationWarning في Odoo عند تحميل الوحدات.

## المشكلة
عند تحميل الوحدات في Odoo، يظهر تحذير:
```
DeprecationWarning: nodes.Node.traverse() is obsoleted by Node.findall()
```

## الحل
تقوم هذه الوحدة بتطبيق **monkey patch** على `MyFilterMessages.apply()` في `ir_module.py`
لتستخدم `findall()` بدلاً من `traverse()` المستهلك.

## المزايا
- ✅ يحافظ على الإصلاح حتى بعد تحديث Odoo
- ✅ لا يتطلب تعديل الملفات الأساسية في Odoo
- ✅ آمن 100% - لا يؤثر على الوظائف الأساسية

## التثبيت

### من واجهة Odoo:
1. اذهب إلى **Apps** > **Apps**
2. ابحث عن "Fix Docutils Deprecation Warning"
3. اضغط **Install**

### من Terminal:
```bash
sudo -u odoo /opt/odoo/venv/bin/python /opt/odoo/odoo-bin \
  -c /etc/odoo.conf \
  -i fix_docutils_warning \
  -d odoo_samdo_db_v2 \
  --stop-after-init
```

## كيفية العمل
تقوم الوحدة بتطبيق monkey patch عند تحميلها، مما يجعل `MyFilterMessages.apply()` يستخدم
`findall()` بدلاً من `traverse()` بدون الحاجة لتعديل الملف الأصلي.

## ملاحظات
- هذه الوحدة تعمل فقط على Odoo 18.0
- لا تحتاج إلى إعادة تشغيل Odoo بعد التثبيت
- التحذيرات ستختفي فوراً بعد التثبيت

