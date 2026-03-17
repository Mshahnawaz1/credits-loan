from datetime import date
from dateutil.relativedelta import relativedelta
from django.http import JsonResponse

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .models import Customer, Loan
from .serializers import (
    RegisterRequestSerializer, CheckEligibilityRequestSerializer,
    CreateLoanRequestSerializer,
)
from .utils import calculate_credit_score, calculate_monthly_installment, get_corrected_interest_rate

def index(request):
    return JsonResponse({"message": "hello"})

class RegisterView(APIView):
    def post(self, request):
        serializer = RegisterRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        monthly_income = data['monthly_income']

        # Round approved_limit to nearest lakh (100,000)
        raw_limit = 36 * monthly_income
        approved_limit = round(raw_limit / 100000) * 100000

        customer = Customer.objects.create(
            first_name=data['first_name'],
            last_name=data['last_name'],
            age=data['age'],
            phone_number=data['phone_number'],
            monthly_salary=monthly_income,
            approved_limit=approved_limit,
        )

        return Response({
            'customer_id': customer.id,
            'name': f"{customer.first_name} {customer.last_name}",
            'age': customer.age,
            'monthly_income': monthly_income,
            'approved_limit': approved_limit,
            'phone_number': customer.phone_number,
        }, status=status.HTTP_201_CREATED)


class CheckEligibilityView(APIView):
    def post(self, request):
        serializer = CheckEligibilityRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        try:
            customer = Customer.objects.get(id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        loan_amount = data['loan_amount']
        interest_rate = data['interest_rate']
        tenure = data['tenure']

        # Rule: if current EMIs > 50% of salary, reject
        active_loans = customer.loans.filter(end_date__gte=date.today())
        current_emi_total = sum(l.monthly_repayment for l in active_loans)
        if current_emi_total > 0.5 * customer.monthly_salary:
            return Response({
                'customer_id': customer.id,
                'approval': False,
                'interest_rate': interest_rate,
                'corrected_interest_rate': interest_rate,
                'tenure': tenure,
                'monthly_installment': 0,
            })

        credit_score = calculate_credit_score(customer)
        can_approve, corrected_rate = get_corrected_interest_rate(credit_score, interest_rate)

        monthly_installment = 0
        if can_approve:
            monthly_installment = calculate_monthly_installment(loan_amount, corrected_rate, tenure)

        return Response({
            'customer_id': customer.id,
            'approval': can_approve,
            'interest_rate': interest_rate,
            'corrected_interest_rate': corrected_rate,
            'tenure': tenure,
            'monthly_installment': monthly_installment,
        })


class CreateLoanView(APIView):
    def post(self, request):
        serializer = CreateLoanRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        data = serializer.validated_data
        try:
            customer = Customer.objects.get(id=data['customer_id'])
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        loan_amount = data['loan_amount']
        interest_rate = data['interest_rate']
        tenure = data['tenure']

        # Rule: if current EMIs > 50% of salary, reject
        active_loans = customer.loans.filter(end_date__gte=date.today())
        current_emi_total = sum(l.monthly_repayment for l in active_loans)
        if current_emi_total > 0.5 * customer.monthly_salary:
            return Response({
                'loan_id': None,
                'customer_id': customer.id,
                'loan_approved': False,
                'message': 'Current EMIs exceed 50% of monthly salary.',
                'monthly_installment': 0,
            })

        credit_score = calculate_credit_score(customer)
        can_approve, corrected_rate = get_corrected_interest_rate(credit_score, interest_rate)

        if not can_approve:
            return Response({
                'loan_id': None,
                'customer_id': customer.id,
                'loan_approved': False,
                'message': f'Loan not approved. Credit score {credit_score} is too low.',
                'monthly_installment': 0,
            })

        monthly_installment = calculate_monthly_installment(loan_amount, corrected_rate, tenure)
        start_date = date.today()
        end_date = start_date + relativedelta(months=tenure)

        loan = Loan.objects.create(
            customer=customer,
            loan_amount=loan_amount,
            tenure=tenure,
            interest_rate=corrected_rate,
            monthly_repayment=monthly_installment,
            emis_paid_on_time=0,
            start_date=start_date,
            end_date=end_date,
        )

        return Response({
            'loan_id': loan.id,
            'customer_id': customer.id,
            'loan_approved': True,
            'message': 'Loan approved successfully.',
            'monthly_installment': monthly_installment,
        }, status=status.HTTP_201_CREATED)


class ViewLoanView(APIView):
    def get(self, request, loan_id):
        try:
            loan = Loan.objects.select_related('customer').get(id=loan_id)
        except Loan.DoesNotExist:
            return Response({'error': 'Loan not found'}, status=status.HTTP_404_NOT_FOUND)

        customer = loan.customer
        return Response({
            'loan_id': loan.id,
            'customer': {
                'id': customer.id,
                'first_name': customer.first_name,
                'last_name': customer.last_name,
                'phone_number': customer.phone_number,
                'age': customer.age,
            },
            'loan_amount': loan.loan_amount,
            'interest_rate': loan.interest_rate,
            'monthly_installment': loan.monthly_repayment,
            'tenure': loan.tenure,
        })


class ViewLoansView(APIView):
    def get(self, request, customer_id):
        try:
            customer = Customer.objects.get(id=customer_id)
        except Customer.DoesNotExist:
            return Response({'error': 'Customer not found'}, status=status.HTTP_404_NOT_FOUND)

        loans = customer.loans.all()
        result = [
            {
                'loan_id': loan.id,
                'loan_amount': loan.loan_amount,
                'interest_rate': loan.interest_rate,
                'monthly_installment': loan.monthly_repayment,
                'repayments_left': max(0, loan.tenure - loan.emis_paid_on_time),
            }
            for loan in loans
        ]
        return Response(result)
