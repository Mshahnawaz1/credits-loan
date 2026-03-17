from django.apps import AppConfig

class LoansConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'loans'

    def ready(self):
        """
        Runs when Django starts; triggers background ingestion,
        which itself waits for migrations via wait_for_table.
        """
        from loans.tasks import run_ingestion_in_background
        run_ingestion_in_background()