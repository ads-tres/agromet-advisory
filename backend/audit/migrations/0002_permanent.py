"""The database itself refuses to change or remove a log entry."""

from django.db import migrations

ADD = """
CREATE FUNCTION audit_entry_is_permanent() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'Log entries can''t be changed or deleted';
END;
$$ LANGUAGE plpgsql;
CREATE TRIGGER audit_entry_permanent BEFORE UPDATE OR DELETE ON audit_entry
    FOR EACH ROW EXECUTE FUNCTION audit_entry_is_permanent();
"""
REMOVE = """
DROP TRIGGER audit_entry_permanent ON audit_entry;
DROP FUNCTION audit_entry_is_permanent();
"""


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_log")]
    operations = [migrations.RunSQL(ADD, REMOVE)]
