from datetime import date


def calculate_credit_score(customer):
    """
    Credit score out of 100 based on:
    i.   Past loans paid on time
    ii.  Number of loans taken
    iii. Loan activity in current year
    iv.  Loan approved volume
    v.   If sum of current loans > approved limit => score = 0
    """
    loans = customer.loans.all()

    # Rule v: if current debt > approved limit, score = 0
    current_loans = loans.filter(end_date__gte=date.today())
    current_loan_sum = sum(l.loan_amount for l in current_loans)
    if current_loan_sum > customer.approved_limit:
        return 0

    if not loans.exists():
        return 50  # neutral score for new customers

    total_loans = loans.count()
    total_emis = sum(l.tenure for l in loans)
    emis_on_time = sum(l.emis_paid_on_time for l in loans)

    # i. EMIs paid on time ratio (40 points)
    on_time_ratio = emis_on_time / total_emis if total_emis > 0 else 0
    score_on_time = on_time_ratio * 40

    # ii. Number of loans (10 points, fewer is better, cap at 5)
    score_num_loans = max(0, 10 - (total_loans - 1) * 2)

    # iii. Loan activity in current year (20 points)
    current_year = date.today().year
    loans_this_year = loans.filter(start_date__year=current_year).count()
    score_activity = min(20, loans_this_year * 5)

    # iv. Loan approved volume (30 points)
    total_volume = sum(l.loan_amount for l in loans)
    volume_ratio = min(1, total_volume / (customer.approved_limit * 5)) if customer.approved_limit > 0 else 0
    score_volume = (1 - volume_ratio) * 30  # less utilized = better score

    total_score = score_on_time + score_num_loans + score_activity + score_volume
    return round(min(100, max(0, total_score)))


def calculate_monthly_installment(loan_amount, annual_interest_rate, tenure_months):
    """Compound interest EMI formula"""
    if annual_interest_rate == 0:
        return round(loan_amount / tenure_months, 2)
    r = annual_interest_rate / (12 * 100)  # monthly rate
    emi = loan_amount * r * (1 + r) ** tenure_months / ((1 + r) ** tenure_months - 1)
    return round(emi, 2)


def get_corrected_interest_rate(credit_score, requested_rate):
    """Returns (can_approve, corrected_rate)"""
    if credit_score > 50:
        return True, requested_rate
    elif 30 < credit_score <= 50:
        min_rate = 12
        return True, max(requested_rate, min_rate)
    elif 10 < credit_score <= 30:
        min_rate = 16
        return True, max(requested_rate, min_rate)
    else:
        return False, requested_rate
