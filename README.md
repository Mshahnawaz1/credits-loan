# Credit Approval System
Data ingestion runs automatically via a threaded function, as background tasks on startup.

## Setup
Using docker run the build
```bash
docker-compose up --build
```

The app runs on http://localhost:8000

### 
## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /register | Register new customer |
| POST | /check-eligibility | Check loan eligibility |
| POST | /create-loan | Create a new loan |
| GET | /view-loan/<loan_id> | View loan details |
| GET | /view-loans/<customer_id> | View all loans for a customer |

## Sample Requests

### Register
```json
POST /register
{
  "first_name": "John",
  "last_name": "Doe",
  "age": 30,
  "monthly_income": 50000,
  "phone_number": 9999999999
}
```

### Check Eligibility
```json
POST /check-eligibility
{
  "customer_id": 1,
  "loan_amount": 100000,
  "interest_rate": 10,
  "tenure": 12
}
```

### Create Loan
```json
POST /create-loan
{
  "customer_id": 1,
  "loan_amount": 100000,
  "interest_rate": 10,
  "tenure": 12
}
```
### Testing

apis
create-loan
![alt text](static/image-1.png)

check eligiblity
![alt text](static/image-2.png)

## Database
tables 
![alt text](static/image.png)

loans
![alt text](static/image-3.png)

customer
![alt text](static/image-4.png)