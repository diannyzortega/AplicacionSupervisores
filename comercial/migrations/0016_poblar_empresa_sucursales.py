# Generated manually to populate Sucursal.empresa from branch names
from django.db import migrations


def poblar_empresas(apps, schema_editor):
    Sucursal = apps.get_model('comercial', 'Sucursal')
    for s in Sucursal.objects.all():
        nombre = (s.nombre_sucursal or '').strip().lower()
        if 'dlg' in nombre:
            s.empresa = 'DLG'
        elif 'dhg' in nombre:
            s.empresa = 'DHG'
        else:
            s.empresa = 'Chargon'
        s.save(update_fields=['empresa'])


class Migration(migrations.Migration):

    dependencies = [
        ('comercial', '0015_categoria_empresa_resultadostarde_clts_con_4_sku_and_more'),
    ]

    operations = [
        migrations.RunPython(poblar_empresas, migrations.RunPython.noop),
    ]
