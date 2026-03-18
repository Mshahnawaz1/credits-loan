
## Issues and resolutions
1. When creating a django database with docker, make sure to create a migrations/__init__.py file.
2. Docker store the dockerfile commands into layer , so to make them reusable try to divide the redundant tasks into layer,like creating the venv in one command then cop

3. The dataset has no current_debt as mentioned in assignment, so initialized them to 0.

``` bash
curl -s -X POST http://localhost:8000/create-loan   -H "Content-Type: application/json"   -d '{"customer_id": 1, "loan_amount": 10, "interest_rate": 10, "tenure": 2}'
```
curl -s -X POST http://localhost:8000/create-loan \
  -H "Content-Type: application/json" \
  -d '{"customer_id": 1, "loan_amount": 100000, "interest_rate": 10, "tenure": 12}'

  curl -s -X POST http://localhost:8000/check-eligibility \
  -H "Content-Type: application/json" \
  -d '{"customer_id": 1, "loan_amount": 100000, "interest_rate": 10, "tenure": 12}'

curl -s -X POST http://localhost:8000/register \
  -H "Content-Type: application/json" \
  -d '{"first_name": "Hola", "last_name": "Go", "age": 30, "monthly_income": 5000, "phone_number": 9876943210}'

# cmd
docker compose exec db psql -U postgres -d credit_db
docker compose exec db psql -U postgres -d credit_db -c "SELECT * FROM loans_loan LIMIT 3;"
docker compose exec db psql -U postgres -d credit_db -c "SELECT * FROM loans_customer LIMIT 3;"


- Got error that id already exists, this is due to the ingestion, and then django tries with the initial id, from 0, which causes error, running this will set the id.
TODO: Need to add this after ingestion .


docker compose exec db psql -U postgres -d credit_db -c "SELECT setval('loans_customer_id_seq', (SELECT MAX(id) FROM loans_customer));"
docker compose exec db psql -U postgres -d credit_db -c "SELECT setval('loans_loan_id_seq', (SELECT MAX(id) FROM loans_loan));"


### Git
```
git rm -r --cached venv
# Add to .gitignore
echo "venv/" >> .gitignore
# Commit the fix
git add .gitignore
git commit -m "remove venv from tracking"   
```