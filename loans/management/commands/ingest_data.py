from django.core.management.base import BaseCommand
from loans.tasks import ingest_customer_data, ingest_loan_data


class Command(BaseCommand):
    help = 'Ingest customer and loan data from Excel files'

    def handle(self, *args, **options):
        self.stdout.write("Ingesting customer data...")
        ingest_customer_data()
        self.stdout.write("Ingesting loan data...")
        ingest_loan_data()
        self.stdout.write(self.style.SUCCESS("Ingestion complete."))
