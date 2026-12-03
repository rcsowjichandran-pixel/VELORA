# Velora Beauty submission

## Website and admin

- [Local storefront](http://localhost:5173/)
- [Local Django admin](http://127.0.0.1:8000/admin/)
- A read-only reviewer account is available in the local database. It can view orders, products, customers, payments, and email logs. Share the credentials separately and privately. Use the owner's existing admin account to demonstrate edits and status changes.

For a local demo, run Django from `backend` with `python manage.py runserver` and React from `frontend` with `npm run dev`. Use the local URLs above. If using a frontend build for a local demo, set `VITE_API_URL=http://127.0.0.1:8000/api/` before building so it connects to the local database through Django.

## Storefront checklist

| Requirement | Implementation and verification |
| --- | --- |
| Homepage and navigation | Homepage includes a campaign banner, product highlights, category navigation, editorial content, reviews, and promotions. |
| Shop, product details, and categories | React routes and Django catalog endpoints provide search, category filters, price sorting, product details, and inventory display. Categories are database records and can be added in admin. |
| Cart, Buy Now, and checkout | Cart quantities are stored in the browser. Checkout uses database prices and validates quantities against available stock. Razorpay and cash on delivery are implemented. |
| Login, registration, and account | Django issues JWTs for customer sign-in. Registration requires email OTP verification. The account page lists orders, and password reset uses an email code. |
| Order tracking | Customers can view their own orders and status history. The status sequence is Order Placed, Processing, Shipped, Out for Delivery, and Delivered. |
| Contact, About, Privacy, and Terms | All pages have React routes. Admin manages contact details and website content. The included legal text describes a demo store and needs review against the actual business before public launch. |
| Responsive design and controls | Responsive styles and keyboard focus are implemented. Desktop, tablet, and mobile browser acceptance testing is still pending. |

## Admin and integrations

Django Admin manages users, categories, products, prices, stock, images, descriptions, orders, homepage banners, editorial content, contact submissions, and store settings. Staff can update order statuses. Payment attempts, order status history, and email results are available in admin. The local dashboard includes sales, order, customer, and inventory statistics with animated charts.

Razorpay checkout creates gateway orders from server-calculated totals. The API checks the payment signature and verifies the gateway order, currency, amount, and captured status before marking an order paid. Failed or cancelled attempts are recorded and can be retried or switched to cash on delivery. The current online flow deducts stock after capture. If stock runs out in the meantime, the transaction enters manual review. Automated gateway reconciliation and refunds are still pending.

The email system supports registration confirmation, order confirmation, payment confirmation, and status notifications, including dispatch and delivery. The local app uses SMTP. The user confirmed inbox receipt of the registration OTP, account confirmation, order confirmation, and payment confirmation for the local checkout. Automated tests cover dispatch and delivery message generation.

## Database and configuration

The local backend uses SQLite and has 18 active products and six categories. All local migrations are applied. The schema is defined in [Django models](backend/shop/models.py) and [migrations](backend/shop/migrations/).

| Data | Structure |
| --- | --- |
| Catalog | Category → Product. Products store price, stock, active state, and photo references. |
| Commerce | User → Order → OrderItem. Orders also link to Payment attempts and StatusHistory records. |
| Content and support | Site, EditorialBlock, FooterLink, StoreFAQ, StoreReview, and Contact. |
| Email | EmailOTP stores hashed codes. EmailLog records send results. |

The frontend uses `VITE_API_URL` to connect to Django. The backend uses `ALLOWED_HOSTS` and `CORS_ALLOWED_ORIGINS` for the deployed domains. Razorpay requires `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`. With Brevo, set `EMAIL_BACKEND=shop.brevo_email.BrevoEmailBackend`, `BREVO_API_KEY`, and `DEFAULT_FROM_EMAIL` with a verified sender. Use persistent storage and a production media-serving configuration for admin-uploaded images. See [backend setup](backend/README.md).

## Verification and handoff

- All mandatory storefront URLs returned HTTP 200 on localhost and served the React app shell. Signed-in browser flows still require testing.
- The local admin login and product, category, and site-content APIs returned HTTP 200. Account and order endpoints returned the expected HTTP 401 for unauthenticated requests. The product API allowed requests from the local storefront origin.
- All 38 local Django tests passed, and the migration check found no changes. Tests cover registration and OTP, admin permissions, Razorpay success and failure logic, stock updates, order tracking, and email generation. The automated checkout journey uses a simulated Razorpay gateway and in-memory email.
- The local browser checkout created order VEL-2 for ₹699 with a captured Razorpay test payment. The customer completed OTP registration, and the four registration and purchase emails reached the inbox.
- At the latest check, VEL-2 had only the Order Placed status. A manual check of dispatch and delivery emails and customer tracking is still pending. Share reviewer access through a private channel.

## Automatic tracking demonstration

From `backend`, set `DEBUG=1` for the worker process and run `python manage.py advance_demo_orders --order 2 --watch` for test order VEL-2. The worker checks once per minute and advances one stage once an hour has passed since the previous status. It records each stage and sends the existing status email. The scoped worker exits after delivery. Stop it earlier with Ctrl+C if running in a terminal. Run without `--watch` for a single scheduled check, or omit `--order` to process eligible orders in a dedicated test database. This is a local delivery simulation for paid Razorpay test orders.
