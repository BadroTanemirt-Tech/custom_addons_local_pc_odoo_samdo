-- سكريبت للتحقق من البيانات قبل وبعد الترحيل

-- 1. التحقق من البيانات الحالية قبل الترحيل
SELECT 
    'Before Migration' as status,
    COUNT(*) as total_records,
    COUNT(spare_name_id) as records_with_spare_name
FROM customer_need_line;

-- 2. التحقق من البيانات بعد حفظ النسخة المؤقتة
SELECT 
    'After Backup' as status,
    COUNT(*) as total_records,
    COUNT(old_spare_name_id) as records_with_old_spare_name,
    COUNT(spare_name_id) as records_with_spare_name
FROM customer_need_line;

-- 3. التحقق من البيانات بعد الترحيل
SELECT 
    'After Migration' as status,
    COUNT(*) as total_records,
    COUNT(old_spare_name_id) as records_with_old_spare_name,
    COUNT(spare_name_id) as records_with_new_spare_name
FROM customer_need_line;

-- 4. مقارنة الأسماء القديمة والجديدة
SELECT 
    cnl.id,
    old_name.name as old_spare_name,
    new_name.name as new_spare_name,
    CASE 
        WHEN old_name.name = new_name.name THEN 'MATCH'
        ELSE 'DIFFERENT'
    END as comparison
FROM customer_need_line cnl
LEFT JOIN spare_part_master_name old_name ON cnl.old_spare_name_id = old_name.id
LEFT JOIN spare_part_master_name_v2 new_name ON cnl.spare_name_id = new_name.id
WHERE cnl.old_spare_name_id IS NOT NULL
LIMIT 10;