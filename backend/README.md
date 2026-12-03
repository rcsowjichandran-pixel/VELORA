# Velora Beauty
Django training project. Windows PowerShell setup from this folder:

    py -3.12 -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python manage.py migrate
    python manage.py seed
    python manage.py createsuperuser
    python manage.py runserver

Use Python 3.12 or 3.13. Open the React storefront on port 5173 and the Django admin at http://127.0.0.1:8000/admin/.

In admin, open **Products**, **Categories**, or **Storefront settings** to preview a photo, upload a replacement, or enter an external image URL. A saved upload takes priority over an external URL. Clearing both restores the bundled photo when one is available. The dashboard shows paid sales, order and customer counts, active products, low- and out-of-stock inventory, and open messages. Use **Contacts** to mark messages as resolved.

Settings are loaded from `backend/.env`; copy `.env.example` as a starting point. Customers can start a chat without providing a name or email; the first message creates a conversation marked **Guest**. The chat uses Django Channels with an in-memory layer for local development. Set `REDIS_URL` to a Redis connection string in production so chat messages can reach clients across multiple server workers. Set `GEMINI_API_KEY` on the backend for open-ended beauty answers; it must never be placed in frontend configuration. The assistant answers simple greetings and clearly unrelated topics locally, and is otherwise instructed to answer only cosmetics and beauty questions and to refer medical concerns to a qualified professional. Provider errors are shown in the chat so customers can retry. Restrict the key to the Generative Language API in Google Cloud, and use server-side key restrictions where available; API key restrictions do not enforce topic restrictions. Staff can open **Chat conversations** in Django Admin and reply in the conversation's message inline.

New React signups are created only after the email verification code is confirmed. Codes expire after 10 minutes, allow five attempts, and are limited to five sends per hour with a 60-second resend cooldown. OTP endpoints are also throttled to 20 requests per hour per IP. **Forgot password?** sends a reset code to the account email and lets the customer set a new password. A verified signup receives an account confirmation email; successful payment sends separate order and payment confirmations. Customers can open an order from **My account** to see its current status, refresh tracking, and review timestamped status history. Admin order-status changes send status-specific notifications for processing, dispatch, out-for-delivery, and delivery. Email send attempts and failures are recorded in **Email logs**. In local development the default console email backend prints emails in the backend terminal. Configure SMTP credentials in `backend/.env` to deliver email to customers; never commit those credentials.

In production, serve collected static files and the configured `MEDIA_URL` from persistent storage. `MEDIA_ROOT` defaults to `backend/media/` and Django serves it locally while `DEBUG=1`. Set `STOREFRONT_URL` to point the admin's **View site** link to the deployed React app. Run the ASGI app with Daphne (for example, `daphne -b 0.0.0.0 -p 8000 velora.asgi:application`) to support WebSockets; configure `REDIS_URL` for production.

**Storefront settings** controls the campaign image and homepage headings. In **Products**, set **Carousel order** to choose which products appear in the hero strip. Lower numbers display first. **Categories** has a separate **Storefront order** for the discovery filters and collection tiles. Use **Editorial blocks** to edit or replace the story, newsletter, and footer images and copy. The **Store FAQs** list controls FAQ order and visibility. Reviews submitted on product pages wait in **Store reviews** until published. The newsletter form adds email addresses to **Newsletter subscribers** for staff to manage.

In **Editorial blocks**, use **About page** for the About introduction, portrait, and feature cards. In its body, separate cards with a blank line and put each card heading on its own first line. Use **Blog page** for the journal article and its optional image. Contact form messages appear in **Contacts**. Live chat threads appear in **Chat conversations**, where staff can reply in the message inline.

Use **Footer links** to manage the labels, destinations, and order of shop, help, policy, and social links. The demo Instagram, Facebook, YouTube, and TikTok links open the platforms’ homepages. Replace their destinations with profile URLs whenever you have them. In **Storefront settings**, update the footer email destination (the demo uses `hello@velora.example`) and the Privacy and Terms pages. A line starting with `## ` becomes a policy section heading, and blank lines separate paragraphs.

Newsletter signups send one confirmation when email delivery is configured. To deliver to a real inbox, set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, and `DEFAULT_FROM_EMAIL` in the local `backend/.env`, using your mail provider's SMTP settings and a verified sender. Restart Django after changing the file. **Newsletter subscribers** shows the confirmation timestamp and **Email logs** shows the send result.

### Demo catalog photography

Each fictional product has a primary stock photo and a separate illustrative photo for the homepage discovery section. In admin, open a product and use **Discovery hover photo** to preview the alternate, upload a replacement, or enter an image URL. [Pexels license](https://www.pexels.com/license/)

| Product | Primary photo | Discovery hover photo |
| --- | --- | --- |
| Gentle Daily Cleanser | [Pexels 6689393](https://www.pexels.com/photo/6689393/) | [Pexels 6689391](https://www.pexels.com/photo/6689391/) |
| Rose Toner | [Pexels 17220087](https://www.pexels.com/photo/17220087/) | [Pexels 17220092](https://www.pexels.com/photo/17220092/) |
| Cream Cleanser | [Pexels 6223591](https://www.pexels.com/photo/6223591/) | [Pexels 13095735](https://www.pexels.com/photo/13095735/) |
| Hydrating Serum | [Pexels 36433296](https://www.pexels.com/photo/36433296/) | [Pexels 16650943](https://www.pexels.com/photo/16650943/) |
| Botanical Serum | [Pexels 12602360](https://www.pexels.com/photo/12602360/) | [Pexels 8490222](https://www.pexels.com/photo/8490222/) |
| Daily Serum | [Pexels 34939693](https://www.pexels.com/photo/34939693/) | [Pexels 30229017](https://www.pexels.com/photo/30229017/) |
| Daily Cream | [Pexels 6645252](https://www.pexels.com/photo/6645252/) | [Pexels 24602070](https://www.pexels.com/photo/24602070/) |
| Light Gel Cream | [Pexels 4627144](https://www.pexels.com/photo/4627144/) | [Pexels 14798571](https://www.pexels.com/photo/14798571/) |
| Night Cream | [Pexels 38994558](https://www.pexels.com/photo/38994558/) | [Pexels 12481110](https://www.pexels.com/photo/12481110/) |
| Body Lotion | [Pexels 10897817](https://www.pexels.com/photo/10897817/) | [Pexels 10744792](https://www.pexels.com/photo/10744792/) |
| Body Wash | [Pexels 10928901](https://www.pexels.com/photo/10928901/) | [Pexels 8015781](https://www.pexels.com/photo/8015781/) |
| Hand Cream | [Pexels 11464478](https://www.pexels.com/photo/11464478/) | [Pexels 13525833](https://www.pexels.com/photo/13525833/) |
| Gentle Shampoo | [Pexels 16973307](https://www.pexels.com/photo/16973307/) | [Pexels 12998418](https://www.pexels.com/photo/12998418/) |
| Daily Conditioner | [Pexels 30771949](https://www.pexels.com/photo/30771949/) | [Pexels 16253706](https://www.pexels.com/photo/16253706/) |
| Hair Mask | [Pexels 7148531](https://www.pexels.com/photo/7148531/) | [Pexels 7428102](https://www.pexels.com/photo/7428102/) |
| Daily Essentials Set | [Pexels 6215308](https://www.pexels.com/photo/6215308/) | [Pexels 11436269](https://www.pexels.com/photo/11436269/) |
| Care Ritual Set | [Pexels 4841319](https://www.pexels.com/photo/4841319/) | [Pexels 28482018](https://www.pexels.com/photo/28482018/) |
| Travel Collection | [Pexels 5209339](https://www.pexels.com/photo/5209339/) | [Pexels 27694097](https://www.pexels.com/photo/27694097/) |

Before starting server set PowerShell environment variables:

    $env:RAZORPAY_KEY_ID='your_test_key'
    $env:RAZORPAY_KEY_SECRET='your_test_secret'
    $env:EMAIL_BACKEND='django.core.mail.backends.smtp.EmailBackend'
    $env:EMAIL_HOST='smtp-relay.brevo.com'
    $env:EMAIL_HOST_USER='your_smtp_login'
    $env:EMAIL_HOST_PASSWORD='your_smtp_key'
    $env:DEFAULT_FROM_EMAIL='your_verified_sender'

Default email backend prints notifications to terminal, not real delivery. Use an approved provider account with appropriate adult assistance if required. Never commit secrets. Razorpay's public key ID is returned to the storefront; the key secret stays in backend environment settings. Checkout totals are calculated from catalog prices on the server, and Razorpay verification checks the signature, gateway order, amount, currency, and captured state before marking an order paid. Customers can also choose cash on delivery; those orders remain unpaid until cash is collected, reserve stock when placed, and are identified by payment method in Django Admin. After a failed Razorpay attempt, customers can retry on the same order or switch that order to cash on delivery. Razorpay payment records show the amount, gateway references, state, and creation time. Captured payments with unavailable stock are marked for manual review; production needs verified webhooks, refund/reconciliation process and robust concurrency tests. Policies are demo placeholders, not production legal documents.

Database: Django auth User; Category -> Product; User -> Order -> OrderItem, Payment, StatusHistory; Site, Contact, EmailLog. Cart stored in session. Address stored on order. Admin manages products, categories, users, orders, site content, contact messages and read-only transaction/email history.

Render: set SECRET_KEY, DEBUG=0, ALLOWED_HOSTS to deployment hostname, DATABASE_URL to persistent PostgreSQL URL, REDIS_URL, and provider credentials above. Build: pip install -r requirements.txt && python manage.py migrate && python manage.py collectstatic --noinput. Start with Daphne using the ASGI command above. Seed and create admin once using an authorized shell. No deployment performed.

To send Velora mail over Brevo's HTTPS API, set these variables on the Django backend service and deploy:

- `EMAIL_BACKEND=shop.brevo_email.BrevoEmailBackend`
- `BREVO_API_KEY` with a key from the **API Keys** tab in Brevo.
- `DEFAULT_FROM_EMAIL` with a verified Brevo sender, optionally formatted as `VELORA <sender@example.com>`.

SMTP login, SMTP key and port settings apply only when using the SMTP backend. Request a fresh OTP and check **Email logs** in Django Admin and **Transactional → Logs** in Brevo. API acceptance indicates Brevo took the message for processing. Check Brevo for the delivery result.

Acceptance checks: homepage, responsive nav, search/filter, category creation, registration/login, cart quantity controls and removal, checkout with COD or successful/failed Razorpay test payment, stock decrement once, tracking access restricted to owner, status update and emails, dashboard counts, contact form, live customer chat and editable policies. Verify real provider delivery and payment scenarios before claiming completion.

## Photography update
Bundled AI-generated collection photography is used as the default for each category and its products. Individual product image URLs and the homepage banner can override these defaults in admin. Collection photos are illustrative, not exact individual SKU photographs.
