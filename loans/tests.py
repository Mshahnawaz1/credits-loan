from datetime import date, timedelta
from django.test import TestCase
from rest_framework.test import APITestCase
from rest_framework import status

from .models import Customer, Loan
from .utils import calculate_credit_score, calculate_monthly_installment, get_corrected_interest_rate


# ──────────────────────────────────────────────
# Utility / Unit Tests
# ──────────────────────────────────────────────

class TestCalculateMonthlyInstallment(TestCase):
    def test_basic_emi(self):
        emi = calculate_monthly_installment(100000, 12, 12)
        # At 12% annual, 12 months: ~8884.88
        self.assertAlmostEqual(emi, 8884.88, places=1)

    def test_zero_interest(self):
        emi = calculate_monthly_installment(120000, 0, 12)
        self.assertAlmostEqual(emi, 10000.0, places=1)


class TestGetCorrectedInterestRate(TestCase):
    def test_score_above_50_approves_any_rate(self):
        approved, rate = get_corrected_interest_rate(60, 8)
        self.assertTrue(approved)
        self.assertEqual(rate, 8)

    def test_score_30_to_50_corrects_rate_below_12(self):
        approved, rate = get_corrected_interest_rate(40, 8)
        self.assertTrue(approved)
        self.assertEqual(rate, 12)

    def test_score_30_to_50_keeps_rate_above_12(self):
        approved, rate = get_corrected_interest_rate(40, 15)
        self.assertTrue(approved)
        self.assertEqual(rate, 15)

    def test_score_10_to_30_corrects_rate_below_16(self):
        approved, rate = get_corrected_interest_rate(20, 12)
        self.assertTrue(approved)
        self.assertEqual(rate, 16)

    def test_score_below_10_rejects(self):
        approved, rate = get_corrected_interest_rate(5, 20)
        self.assertFalse(approved)

    def test_score_0_rejects(self):
        approved, rate = get_corrected_interest_rate(0, 20)
        self.assertFalse(approved)


class TestCreditScore(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            first_name="Test", last_name="User",
            phone_number=9999999999,
            monthly_salary=50000,
            approved_limit=1800000,
            current_debt=0,
        )

    def test_no_loans_returns_neutral(self):
        score = calculate_credit_score(self.customer)
        self.assertEqual(score, 50)

    def test_current_loans_exceed_limit_returns_zero(self):
        # Active loan with amount > approved_limit
        Loan.objects.create(
            customer=self.customer,
            loan_amount=2000000,  # > 1800000
            tenure=24,
            interest_rate=10,
            monthly_repayment=9000,
            emis_paid_on_time=12,
            start_date=date.today() - timedelta(days=30),
            end_date=date.today() + timedelta(days=365),
        )
        score = calculate_credit_score(self.customer)
        self.assertEqual(score, 0)

    def test_good_repayment_history_gives_high_score(self):
        # All EMIs paid on time
        Loan.objects.create(
            customer=self.customer,
            loan_amount=100000,
            tenure=12,
            interest_rate=10,
            monthly_repayment=8800,
            emis_paid_on_time=12,  # 100% on time
            start_date=date.today() - timedelta(days=365),
            end_date=date.today() - timedelta(days=1),  # completed
        )
        score = calculate_credit_score(self.customer)
        self.assertGreater(score, 50)


# ──────────────────────────────────────────────
# API Integration Tests
# ──────────────────────────────────────────────

class TestRegisterAPI(APITestCase):
    def test_register_creates_customer(self):
        payload = {
            "first_name": "Jane",
            "last_name": "Doe",
            "age": 28,
            "monthly_income": 60000,
            "phone_number": 9876543210,
        }
        response = self.client.post('/register', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertEqual(data['name'], 'Jane Doe')
        self.assertEqual(data['approved_limit'], 2200000)  # round(36*60000 / 100000) * 100000

    def test_register_missing_fields_returns_400(self):
        response = self.client.post('/register', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class TestCheckEligibilityAPI(APITestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            first_name="John", last_name="Smith",
            age=35, phone_number=9876543210,
            monthly_salary=100000,
            approved_limit=3600000,
            current_debt=0,
        )

    def test_invalid_customer_returns_404(self):
        payload = {"customer_id": 9999, "loan_amount": 100000, "interest_rate": 10, "tenure": 12}
        response = self.client.post('/check-eligibility', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_eligible_customer_approved(self):
        payload = {
            "customer_id": self.customer.id,
            "loan_amount": 100000,
            "interest_rate": 15,
            "tenure": 12,
        }
        response = self.client.post('/check-eligibility', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIn('approval', data)
        self.assertIn('monthly_installment', data)

    def test_emi_exceeds_50_percent_salary_rejected(self):
        # Create active loan with huge EMI
        Loan.objects.create(
            customer=self.customer,
            loan_amount=5000000,
            tenure=60,
            interest_rate=10,
            monthly_repayment=60000,  # > 50% of 100000
            emis_paid_on_time=0,
            start_date=date.today() - timedelta(days=30),
            end_date=date.today() + timedelta(days=1800),
        )
        payload = {
            "customer_id": self.customer.id,
            "loan_amount": 100000,
            "interest_rate": 10,
            "tenure": 12,
        }
        response = self.client.post('/check-eligibility', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.json()['approval'])


class TestCreateLoanAPI(APITestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            first_name="Alice", last_name="Wong",
            age=30, phone_number=9123456789,
            monthly_salary=80000,
            approved_limit=2880000,
            current_debt=0,
        )

    def test_loan_created_for_eligible_customer(self):
        payload = {
            "customer_id": self.customer.id,
            "loan_amount": 100000,
            "interest_rate": 15,
            "tenure": 12,
        }
        response = self.client.post('/create-loan', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        data = response.json()
        self.assertTrue(data['loan_approved'])
        self.assertIsNotNone(data['loan_id'])

    def test_invalid_customer_returns_404(self):
        payload = {"customer_id": 9999, "loan_amount": 100000, "interest_rate": 10, "tenure": 12}
        response = self.client.post('/create-loan', payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class TestViewLoanAPI(APITestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            first_name="Bob", last_name="Jones",
            age=40, phone_number=9000000001,
            monthly_salary=70000,
            approved_limit=2520000,
        )
        self.loan = Loan.objects.create(
            customer=self.customer,
            loan_amount=200000,
            tenure=24,
            interest_rate=12,
            monthly_repayment=9416,
            emis_paid_on_time=6,
            start_date=date.today() - timedelta(days=180),
            end_date=date.today() + timedelta(days=540),
        )

    def test_view_loan_returns_correct_data(self):
        response = self.client.get(f'/view-loan/{self.loan.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(data['loan_id'], self.loan.id)
        self.assertEqual(data['customer']['first_name'], 'Bob')

    def test_view_nonexistent_loan_returns_404(self):
        response = self.client.get('/view-loan/99999')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class TestViewLoansAPI(APITestCase):
    def setUp(self):
        self.customer = Customer.objects.create(
            first_name="Carol", last_name="Davis",
            age=45, phone_number=9000000002,
            monthly_salary=90000,
            approved_limit=3240000,
        )
        Loan.objects.create(
            customer=self.customer, loan_amount=150000, tenure=12,
            interest_rate=10, monthly_repayment=13188, emis_paid_on_time=3,
            start_date=date.today() - timedelta(days=90),
            end_date=date.today() + timedelta(days=275),
        )
        Loan.objects.create(
            customer=self.customer, loan_amount=250000, tenure=24,
            interest_rate=14, monthly_repayment=12021, emis_paid_on_time=10,
            start_date=date.today() - timedelta(days=300),
            end_date=date.today() + timedelta(days=420),
        )

    def test_view_loans_returns_list(self):
        response = self.client.get(f'/view-loans/{self.customer.id}')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertEqual(len(data), 2)
        self.assertIn('repayments_left', data[0])

    def test_view_loans_nonexistent_customer_returns_404(self):
        response = self.client.get('/view-loans/99999')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
