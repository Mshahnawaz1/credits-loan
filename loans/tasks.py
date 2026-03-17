import os
import threading
import openpyxl
import time

from django.conf import settings
from django.db import connection

from loans.models import Customer
from loans.models import Customer, Loan

def ingest_customer_data():
    path = os.path.join(settings.BASE_DIR, 'data', 'customer_data.xlsx')
    if not os.path.exists(path):
        print("[ingest] customer_data.xlsx not found in data/")
        return

    wb = openpyxl.load_workbook(path)
    ws = wb.active
    count = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        customer_id, first_name, last_name, age, phone_number, monthly_salary, approved_limit = row
        if customer_id is None:
            continue
        Customer.objects.update_or_create(
            id=int(customer_id),
            defaults={
                'first_name': first_name or '',
                'last_name': last_name or '',
                'age' : age or 0,
                'phone_number': str(phone_number) if phone_number else "",
                'monthly_salary': int(monthly_salary) if monthly_salary else 0,
                'approved_limit': int(approved_limit) if approved_limit else 0,
                'current_debt': 0,
            }
        )
        # print("ingested customer: ", count)
        count += 1
    print(f"[ingest] Ingested {count} customers")


def ingest_loan_data():
    path = os.path.join(settings.BASE_DIR, 'data', 'loan_data.xlsx')
    if not os.path.exists(path):
        print("[ingest] loan_data.xlsx not found in data/")
        return

    wb = openpyxl.load_workbook(path)
    ws = wb.active
    count = 0
    for row in ws.iter_rows(min_row=2, values_only=True):
        customer_id, loan_id, loan_amount, tenure, interest_rate, monthly_repayment, emis_paid_on_time, start_date, end_date = row
        if loan_id is None:
            continue
        try:
            customer = Customer.objects.get(id=int(customer_id))
        except Customer.DoesNotExist:
            continue
        Loan.objects.update_or_create(
            id=int(loan_id),
            defaults={
                'customer': customer,
                'loan_amount': float(loan_amount) if loan_amount else 0.0,
                'tenure': int(tenure) if tenure else 0,
                'interest_rate': float(interest_rate) if interest_rate else 0.0,
                'monthly_repayment': float(monthly_repayment) if monthly_repayment else 0.0,
                'emis_paid_on_time': int(emis_paid_on_time) if emis_paid_on_time else 0,
                'start_date': start_date,
                'end_date': end_date,
            }
        )
        # print("ingested loans: ", count)
        count += 1
    print(f"[ingest] Ingested {count} loans")

def wait_for_table(table_name, retries=20, delay=2):
    """Keep checking until the table exists (migrations have run)."""
    for i in range(retries):
        try:
            with connection.cursor() as cursor:
                cursor.execute(f"SELECT 1 FROM {table_name} LIMIT 1")
            return True
        except Exception:
            print(f"[ingest] Waiting for DB table '{table_name}'... ({i+1}/{retries})")
            time.sleep(delay)
    raise RuntimeError(f"Table '{table_name}' not available after {retries * delay}s. Did migrations run?")


def run_ingestion_in_background():
    def _run():
        try:
            print("[ingest] Starting background ingestion...")
            wait_for_table('loans_customer')
            ingest_customer_data()
            ingest_loan_data()
            print("[ingest] Background ingestion complete.")
        except Exception as e:
            print(f"[ingest] ERROR: {e}")
            import traceback
            traceback.print_exc()
    thread = threading.Thread(target=_run, daemon=True)
    thread.start()


