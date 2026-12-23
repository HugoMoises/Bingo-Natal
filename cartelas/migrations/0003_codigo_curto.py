import secrets
import string

from django.db import migrations, models

import cartelas.models


def preencher_codigos(apps, schema_editor):
    Cartela = apps.get_model("cartelas", "Cartela")
    usados = set()
    for cartela in Cartela.objects.using(schema_editor.connection.alias).all().iterator():
        while True:
            codigo = "".join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(6))
            if (codigo not in usados and any(c in string.ascii_uppercase for c in codigo)
                    and any(c in string.digits for c in codigo)):
                break
        usados.add(codigo)
        Cartela.objects.using(schema_editor.connection.alias).filter(pk=cartela.pk).update(codigo=codigo)


class Migration(migrations.Migration):
    dependencies = [("cartelas", "0002_sorteio")]
    operations = [
        migrations.RenameField(model_name="cartela", old_name="codigo", new_name="codigo_legado"),
        migrations.AlterField(
            model_name="cartela", name="codigo_legado",
            field=models.UUIDField(null=True, unique=True, editable=False),
        ),
        migrations.AddField(
            model_name="cartela", name="codigo",
            field=models.CharField(max_length=6, null=True, unique=True, editable=False),
        ),
        migrations.RunPython(preencher_codigos),
        migrations.AlterField(
            model_name="cartela", name="codigo",
            field=models.CharField(max_length=6, default=cartelas.models.gerar_codigo, unique=True, editable=False),
        ),
    ]
