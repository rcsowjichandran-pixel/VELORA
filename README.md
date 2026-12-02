# Velora Beauty — React + Django REST Framework
Two separate servers. Python 3.12 recommended, Node 22.

Backend (PowerShell, from backend):
```
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations shop
python manage.py migrate
python manage.py seed
python manage.py createsuperuser
python manage.py runserver
```
Frontend (second terminal, from frontend):
```
npm install
npm run dev
```
Open http://localhost:5173 and admin http://127.0.0.1:8000/admin/.
Set VITE_API_URL in frontend/.env for deployment; set CORS_ALLOWED_ORIGINS and ALLOWED_HOSTS on backend. Use HTTPS and a strong SECRET_KEY in production. Configure Razorpay authorized test credentials and SMTP using backend/README.md (legacy setup notes; storefront URLs there are superseded by React). Never commit secrets. Cart is browser-local; orders, payments, inventory, accounts and content are database-backed. JWT access token stored in sessionStorage; sign in again when expired. Admin remains Django Admin. Category photos are shared among products. Payment reconciliation/webhooks, stock reservation, live delivery, deployment and runtime testing are not completed. Policies and contact information are demo content. Do not use real payments until reviewed. API routes in backend/velora/urls.py. Frontend pages currently grouped in App.jsx; empty scaffold folders are not separate modules.
