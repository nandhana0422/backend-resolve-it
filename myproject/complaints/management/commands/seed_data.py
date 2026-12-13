from django.core.management.base import BaseCommand

from complaints.models import Category

CATEGORIES = {
    "Infrastructure": "Buildings, roads, furniture and maintenance",
    "Electricity": "Power cuts, wiring and lighting",
    "Water Supply": "Water availability, leakage and quality",
    "Internet / IT": "Network, software and computer problems",
    "Cleanliness": "Sanitation and waste management",
    "Staff / Service": "Behaviour or quality of service",
    "Other": "Anything that does not fit the above",
}


class Command(BaseCommand):
    help = "Create the default complaint categories."

    def handle(self, *args, **options):
        for name, description in CATEGORIES.items():
            Category.objects.get_or_create(category_name=name, defaults={"description": description})
        self.stdout.write(self.style.SUCCESS("Categories are ready."))
