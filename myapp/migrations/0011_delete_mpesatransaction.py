from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("myapp", "0010_mpesatransaction"),
    ]

    operations = [
        migrations.DeleteModel(
            name="MpesaTransaction",
        ),
    ]
