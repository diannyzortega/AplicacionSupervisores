# Generated manually to populate Asesor.id_sucursal from supervisor's primary branch
from django.db import migrations


def poblar_sucursal_asesores(apps, schema_editor):
    Asesor = apps.get_model('comercial', 'Asesor')
    UserProfile = apps.get_model('comercial', 'UserProfile')

    for a in Asesor.objects.filter(id_sucursal__isnull=True):
        if a.id_usuario:
            prof = UserProfile.objects.filter(id_usuario=a.id_usuario).first()
            if prof and prof.id_sucursal:
                a.id_sucursal = prof.id_sucursal
                a.save(update_fields=['id_sucursal'])


class Migration(migrations.Migration):

    dependencies = [
        ('comercial', '0017_asesor_id_sucursal_userprofile_sucursales_extra_and_more'),
    ]

    operations = [
        migrations.RunPython(poblar_sucursal_asesores, migrations.RunPython.noop),
    ]
