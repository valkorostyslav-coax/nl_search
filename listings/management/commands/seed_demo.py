from django.core.management.base import BaseCommand

from listings.models import Booking, Property
from listings.seed import seed_demo_data


class Command(BaseCommand):
    help = "Wipe and re-create deterministic demo properties and bookings."

    def add_arguments(self, parser):
        parser.add_argument("--properties", type=int, default=240)
        parser.add_argument("--bookings", type=int, default=450)

    def handle(self, *args, **options):
        seed_demo_data(n_properties=options["properties"], n_bookings=options["bookings"])
        self.stdout.write(
            self.style.SUCCESS(f"Seeded {Property.objects.count()} properties, {Booking.objects.count()} bookings.")
        )
