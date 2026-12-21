from django.core.management.base import BaseCommand

from inventory.alerts import check_low_stock


class Command(BaseCommand):
    help = "Open alerts for low stock and resolve alerts for recovered stock."

    def handle(self, *args, **options):
        opened, resolved = check_low_stock()
        self.stdout.write(f"Opened {opened} alert(s), resolved {resolved}.")
