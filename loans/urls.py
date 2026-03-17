from django.urls import path
from . import views

urlpatterns = [
    path("", views.index), 
    path('register', views.RegisterView.as_view()),
    path('check-eligibility', views.CheckEligibilityView.as_view()),
    path('create-loan', views.CreateLoanView.as_view()),
    path('view-loan/<int:loan_id>', views.ViewLoanView.as_view()),
    path('view-loans/<int:customer_id>', views.ViewLoansView.as_view()),
]
