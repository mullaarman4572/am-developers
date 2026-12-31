import os
import json
import re
import uuid
from functools import wraps
from urllib.parse import quote
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, jsonify, Response
)
from werkzeug.middleware.proxy_fix import ProxyFix
from dotenv import load_dotenv
import database
import email_service
import assistant_service

# Load environment variables from .env
load_dotenv()

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'amdevelopers_super_secret_key_2026')

# Initialize database & tables on startup (SQL Server locally, SQLite fallback on Linux/Render)
database.init_db()

# ==========================================
# CENTRALIZED BUSINESS, PRICING & WHATSAPP CONFIG
# Single source of truth shared across Homepage, Pricing, Calculator & Forms
# ==========================================
PHONE_PRIMARY = '8971987220'
PHONE_SECONDARY = '7821964008'
EMAIL_PRIMARY = 'contact@amdevelopers.in'
DEFAULT_SITE_URL = 'https://am-developers.onrender.com'
WHATSAPP_DEFAULT_MESSAGE = (
    'Hello AM Developers, I am interested in developing a professional website '
    'for my business. Please share the details.'
)

PRICING_PACKAGES = [
    {
        'key': 'starter',
        'name': 'Starter Package',
        'calc_name': 'Starter Business Website',
        'form_service': 'Starter Business Website (₹2,999)',
        'badge': 'Basic',
        'badge_class': 'bg-secondary',
        'price': 2999,
        'price_display': '₹2,999',
        'budget_value': '₹2,999',
        'delivery_days': 3,
        'delivery': '3 – 4 Days',
        'pages': '1 to 3 Custom Pages',
        'support': '30 Days Free Technical Support',
        'hosting_note': 'Domain (.com / .in) & hosting billed separately at actual provider cost. Free setup guidance & 100% ownership.',
        'ideal_for': 'Local businesses, clinics, freelancers, and new shops.',
        'featured': False,
        'cta_label': 'Get Started — Starter',
        'features': [
            '1 to 3 Custom Responsive Pages',
            'Mobile, Tablet & Desktop Ready UI',
            'WhatsApp Instant Chat Button',
            'Smart Contact & Inquiry Lead Form',
            'Google Maps Location Embed',
            'Social Media Profile Links',
            'Basic SEO Title & Meta Tags',
        ],
    },
    {
        'key': 'pro',
        'name': 'Growth / Pro',
        'calc_name': 'Growth / Pro Business Website',
        'form_service': 'Growth / Pro Business Website (₹5,499)',
        'badge': 'Best Value',
        'badge_class': 'bg-cyan text-dark fw-bold',
        'price': 5499,
        'price_display': '₹5,499',
        'budget_value': '₹5,499',
        'delivery_days': 4,
        'delivery': '4 – 5 Days',
        'pages': 'Up to 7 Custom Pages',
        'support': '60 Days Priority Support',
        'hosting_note': 'Domain (.com / .in) & hosting billed separately at actual provider cost. Free deployment & SSL setup support.',
        'ideal_for': 'Growing businesses looking for steady leads and local Google visibility.',
        'featured': True,
        'cta_label': 'Get Started — Growth / Pro',
        'features': [
            'Up to 7 Custom Designed Pages',
            'Brand-Matched Premium Responsive UI',
            'Interactive Quote / Cost Calculator',
            'WhatsApp Dual Founder Lead Routing',
            'Local SEO, Schema & Meta Setup',
            'Google Search Console Setup',
            'High-Speed Performance Optimization',
        ],
    },
    {
        'key': 'ecommerce',
        'name': 'E-Commerce Store',
        'calc_name': 'E-Commerce Online Store',
        'form_service': 'E-Commerce Online Store (₹9,999)',
        'badge': 'E-Shop',
        'badge_class': 'bg-purple',
        'price': 9999,
        'price_display': '₹9,999',
        'budget_value': '₹9,999',
        'delivery_days': 6,
        'delivery': '6 – 7 Days',
        'pages': 'Full Product Catalog + Cart',
        'support': '90 Days Dedicated Support',
        'hosting_note': 'Domain, hosting & payment gateway transaction fees billed directly by providers at actual cost. 100% ownership.',
        'ideal_for': 'Bakeries, boutiques, retail stores, and direct-to-consumer sellers.',
        'featured': False,
        'cta_label': 'Get Started — E-Commerce',
        'features': [
            'Product Catalog & Categories',
            'Interactive Shopping Cart System',
            'WhatsApp 1-Click Order Checkout',
            'UPI & Online Payment Gateway',
            'Admin Panel for Products & Prices',
            'Order Management (SQL Database)',
            'Discount Coupon Codes Feature',
        ],
    },
]

CUSTOM_APP_PACKAGE = {
    'key': 'custom',
    'name': 'Custom Web App',
    'calc_name': 'Custom Web Application',
    'form_service': 'Custom Web Application (₹12,999+)',
    'badge': 'Advanced',
    'price': 12999,
    'price_display': '₹12,999+',
    'budget_value': '₹12,999+',
    'delivery_days': 10,
    'delivery': '10 – 14 Days',
    'support': '90 Days Technical Support',
    'hosting_note': 'Cloud hosting, domain & any paid third-party APIs billed at actual provider cost.',
    'ideal_for': 'Python Flask portals, admin dashboards, booking/tracking tools, and SaaS MVPs.',
}

INQUIRY_WEBSITE_TYPES = [
    'Starter Business Website (₹2,999)',
    'Growth / Pro Business Website (₹5,499)',
    'E-Commerce Online Store (₹9,999)',
    'Custom Web Application (₹12,999+)',
    'Portfolio / Personal Website (₹2,999)',
    'Website Redesign / Speed & SEO Upgrade',
    'Other / General Consultation',
]

INQUIRY_BUDGET_OPTIONS = [
    '₹2,999',
    '₹5,499',
    '₹9,999',
    '₹12,999+',
    'Flexible / Need Recommendation',
]

INQUIRY_FEATURE_OPTIONS = [
    'Mobile Responsive Design',
    'WhatsApp Integration',
    'Online Payments / UPI',
    'Admin CMS Panel',
    'SEO & Google Maps Setup',
    'Lead / Quote Form',
    'Product Catalog & Cart',
    'Custom Dashboard / Booking',
]

def _get_validated_ga_id():
    """Returns GA4 Measurement ID only if explicitly set and validly formatted."""
    raw = os.environ.get('GA_MEASUREMENT_ID', '').strip()
    if re.fullmatch(r'G-[A-Z0-9]{6,15}', raw):
        return raw
    return ''

def _get_site_url():
    env_url = os.environ.get('SITE_URL', '').strip()
    if env_url:
        return env_url.rstrip('/')
    return DEFAULT_SITE_URL

def _build_whatsapp_url(phone, message=None):
    text = message if message is not None else WHATSAPP_DEFAULT_MESSAGE
    return f"https://wa.me/91{phone}?text={quote(text)}"

def _validate_phone(phone_raw):
    digits = re.sub(r'\D', '', phone_raw or '')
    return 10 <= len(digits) <= 15

def _validate_email(email_raw):
    if not email_raw:
        return True
    return bool(re.fullmatch(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', email_raw))

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            flash('Please log in to access the Admin Dashboard.', 'info')
            return redirect(url_for('admin_login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function

# Context processor for global company contact details, pricing & stats
@app.context_processor
def inject_global_data():
    inquiry_stats = database.get_inquiry_stats()
    site_url = _get_site_url()
    return {
        'company_name': 'AM Developers',
        'tagline': 'Custom High-Performance Websites Built for Growing Businesses',
        'phone_primary': PHONE_PRIMARY,
        'phone_secondary': PHONE_SECONDARY,
        'email_primary': EMAIL_PRIMARY,
        'business_hours': 'Mon – Sat: 9:00 AM – 9:00 PM IST',
        'service_area': 'Maharashtra & All India',
        'site_url': site_url,
        'whatsapp_default_message': WHATSAPP_DEFAULT_MESSAGE,
        'whatsapp_primary_url': _build_whatsapp_url(PHONE_PRIMARY),
        'whatsapp_secondary_url': _build_whatsapp_url(PHONE_SECONDARY),
        'whatsapp_url_for': _build_whatsapp_url,
        'pricing_packages': PRICING_PACKAGES,
        'custom_app_package': CUSTOM_APP_PACKAGE,
        'inquiry_website_types': INQUIRY_WEBSITE_TYPES,
        'inquiry_budget_options': INQUIRY_BUDGET_OPTIONS,
        'inquiry_feature_options': INQUIRY_FEATURE_OPTIONS,
        'ga_measurement_id': _get_validated_ga_id(),
        'current_year': 2026,
        'inquiry_stats': inquiry_stats,
        'smtp_configured': email_service.is_smtp_configured()
    }

# ==========================================
# PUBLIC ROUTES
# ==========================================

@app.route('/health')
def health():
    return jsonify({
        'status': 'ok',
        'app': 'am-developers-root',
        'db_backend': database.get_db_backend(),
    })

@app.route('/')
def index():
    featured_projects = database.get_featured_projects()
    return render_template('index.html', active_page='home', featured_projects=featured_projects)

@app.route('/services')
def services():
    return render_template('services.html', active_page='services')

@app.route('/portfolio')
def portfolio():
    category = request.args.get('category', 'All')
    all_projects = database.get_all_projects(category=category)
    return render_template('portfolio.html', active_page='portfolio', projects=all_projects, current_category=category)

@app.route('/pricing')
def pricing():
    return render_template('pricing.html', active_page='pricing')

@app.route('/about')
def about():
    return render_template('about.html', active_page='about')

@app.route('/contact')
def contact():
    return render_template('contact.html', active_page='contact')

@app.route('/privacy')
def privacy():
    return render_template('privacy.html', active_page='privacy')

@app.route('/robots.txt')
def robots_txt():
    site_url = _get_site_url()
    content = (
        "User-agent: *\n"
        "Allow: /\n"
        "Disallow: /admin/\n"
        "Disallow: /api/\n"
        "Disallow: /inquiries\n"
        f"Sitemap: {site_url}/sitemap.xml\n"
    )
    return Response(content, mimetype='text/plain')

@app.route('/sitemap.xml')
def sitemap_xml():
    site_url = _get_site_url()
    pages = [
        ('/', 'weekly', '1.0'),
        ('/services', 'monthly', '0.9'),
        ('/portfolio', 'weekly', '0.9'),
        ('/pricing', 'weekly', '0.9'),
        ('/about', 'monthly', '0.7'),
        ('/contact', 'monthly', '0.9'),
        ('/track-inquiry', 'monthly', '0.5'),
        ('/privacy', 'yearly', '0.3'),
    ]
    urls_xml = '\n'.join(
        f"  <url>\n"
        f"    <loc>{site_url}{path}</loc>\n"
        f"    <changefreq>{freq}</changefreq>\n"
        f"    <priority>{prio}</priority>\n"
        f"  </url>"
        for path, freq, prio in pages
    )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f'{urls_xml}\n'
        '</urlset>\n'
    )
    return Response(xml, mimetype='application/xml')

# Direct link for owners or visitors looking for inquiries
@app.route('/inquiries')
def inquiries_redirect():
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_inquiries'))
    flash('Please log in with your admin credentials to view customer inquiries.', 'info')
    return redirect(url_for('admin_login', next=url_for('admin_inquiries')))

@app.route('/submit-inquiry', methods=['POST'])
def submit_inquiry():
    is_ajax = (
        request.headers.get('X-Requested-With') == 'XMLHttpRequest'
        or request.is_json
    )

    # Anti-spam honeypot: bots typically fill hidden fields
    if request.form.get('website_url', '').strip():
        if is_ajax:
            return jsonify({'status': 'success', 'message': 'Thank you! Your inquiry has been received.'})
        return redirect(url_for('contact'))

    name = request.form.get('name', '').strip()[:150]
    email = request.form.get('email', '').strip()[:150]
    phone = request.form.get('phone', '').strip()[:50]
    business_name = request.form.get('business_name', '').strip()[:150]
    service = request.form.get('service', 'General Inquiry').strip()[:150] or 'General Inquiry'
    budget = request.form.get('budget', 'Flexible').strip()[:100] or 'Flexible'
    features_list = [f.strip()[:60] for f in request.form.getlist('features') if f.strip()]
    extra_features = request.form.get('required_features', '').strip()
    if extra_features and not features_list:
        required_features = extra_features[:500]
    else:
        required_features = ', '.join(dict.fromkeys(features_list))[:500]
    message = request.form.get('message', '').strip()[:4000]
    source = request.form.get('source', 'Contact Form').strip()[:100] or 'Contact Form'

    errors = []
    if len(name) < 2:
        errors.append('Please enter your full name (at least 2 characters).')
    if not _validate_phone(phone):
        errors.append('Please enter a valid 10 to 15 digit phone or WhatsApp number.')
    if not _validate_email(email):
        errors.append('Please enter a valid email address (or leave it blank).')

    if errors:
        error_text = ' '.join(errors)
        if is_ajax:
            return jsonify({'status': 'error', 'errors': errors, 'message': error_text}), 400
        flash(error_text, 'danger')
        return redirect(request.referrer or url_for('contact'))

    inquiry_id = database.add_inquiry(
        name=name,
        email=email,
        phone=phone,
        service=service,
        budget=budget,
        message=message,
        source=source,
        business_name=business_name,
        required_features=required_features,
    )

    # Fetch newly created inquiry
    created_inq = database.get_inquiry(inquiry_id)

    # Automatically send confirmation email if customer provided email
    if email and created_inq:
        try:
            email_service.send_inquiry_confirmation(created_inq, request.host_url)
        except Exception as e:
            print(f"[SUBMIT INQUIRY] Notice: Email confirmation skipped: {e}")

    success_msg = (
        f'Thank you, {name}! Your inquiry #{inquiry_id} has been saved. '
        f'Our founders will contact you shortly — you can track live updates below.'
    )
    flash(success_msg, 'success')

    if is_ajax:
        return jsonify({
            'status': 'success',
            'inquiry_id': inquiry_id,
            'track_url': url_for('track_inquiry', inquiry_id=inquiry_id, new=1),
            'message': success_msg
        })

    # Redirect straight to customer tracking view so they can see their inquiry and messages
    return redirect(url_for('track_inquiry', inquiry_id=inquiry_id, new=1))

# ==========================================
# CUSTOMER INQUIRY TRACKING & MESSAGES
# ==========================================

@app.route('/track-inquiry', methods=['GET', 'POST'])
def track_inquiry():
    query = request.args.get('query', '').strip() or request.form.get('query', '').strip()
    inquiry_id = request.args.get('inquiry_id', type=int) or request.form.get('inquiry_id', type=int)
    is_new = request.args.get('new') == '1'

    current_inquiry = None
    inquiry_messages = []
    matching_inquiries = []

    # If direct inquiry ID is passed
    if inquiry_id:
        current_inquiry = database.get_inquiry(inquiry_id)
        if current_inquiry:
            inquiry_messages = database.get_inquiry_messages(inquiry_id)
            if not query:
                query = str(inquiry_id)

    # If search query provided (email, phone, or id)
    elif query:
        # Check if query is a numeric ID
        cleaned_query = query.lstrip('#').strip()
        if cleaned_query.isdigit():
            current_inquiry = database.get_inquiry(int(cleaned_query))
            if current_inquiry:
                inquiry_messages = database.get_inquiry_messages(current_inquiry['id'])
                matching_inquiries = [current_inquiry]
        
        if not current_inquiry:
            matching_inquiries = database.get_inquiries_by_search(query)
            if len(matching_inquiries) == 1:
                current_inquiry = matching_inquiries[0]
                inquiry_messages = database.get_inquiry_messages(current_inquiry['id'])

    return render_template(
        'track_inquiry.html',
        active_page='track_inquiry',
        current_inquiry=current_inquiry,
        inquiry_messages=inquiry_messages,
        matching_inquiries=matching_inquiries,
        search_query=query,
        is_new=is_new
    )

@app.route('/inquiry/<int:inquiry_id>')
def view_inquiry_direct(inquiry_id):
    """Direct URL bookmark for customers to see their inquiry"""
    return redirect(url_for('track_inquiry', inquiry_id=inquiry_id))

@app.route('/inquiry/<int:inquiry_id>/reply', methods=['POST'])
def customer_inquiry_reply(inquiry_id):
    reply_message = request.form.get('reply_message', '').strip()
    if not reply_message:
        flash('Please enter a message before sending.', 'warning')
        return redirect(url_for('track_inquiry', inquiry_id=inquiry_id))

    inquiry = database.get_inquiry(inquiry_id)
    if not inquiry:
        flash('Inquiry not found.', 'danger')
        return redirect(url_for('track_inquiry'))

    database.add_inquiry_message(
        inquiry_id=inquiry_id,
        sender='customer',
        sender_name=inquiry['name'],
        recipient_email=inquiry['email'] or '',
        subject=f"Client Reply on Ref #{inquiry_id}",
        message=reply_message,
        sent_via_email=0,
        email_status='received'
    )

    flash('Your reply has been posted! AM Developers founders have been notified and will respond.', 'success')
    return redirect(url_for('track_inquiry', inquiry_id=inquiry_id))

# ==========================================
# ADMIN ROUTES
# ==========================================

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    next_url = request.args.get('next') or request.form.get('next')

    if session.get('admin_logged_in'):
        return redirect(next_url or url_for('admin_dashboard'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        admin = database.verify_admin_credentials(username, password)
        if admin:
            session['admin_logged_in'] = True
            session['admin_id'] = admin['id']
            session['admin_user'] = admin['username']
            session['admin_name'] = admin.get('full_name') or admin['username']
            session['admin_role'] = admin.get('role', 'admin')
            flash('Logged in successfully to AM Developers Admin Console.', 'success')
            if next_url and next_url.startswith('/'):
                return redirect(next_url)
            return redirect(url_for('admin_inquiries'))
        else:
            flash('Invalid username or password. Please try again.', 'danger')

    return render_template('admin/login.html', next_url=next_url)

@app.route('/admin/logout')
def admin_logout():
    session.clear()
    flash('You have been logged out safely.', 'info')
    return redirect(url_for('admin_login'))

@app.route('/admin')
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    stats = database.get_inquiry_stats()
    recent_inquiries = database.get_all_inquiries()[:8]
    recent_projects = database.get_all_projects()[:4]
    return render_template(
        'admin/dashboard.html',
        stats=stats,
        recent_inquiries=recent_inquiries,
        recent_projects=recent_projects,
        active_tab='dashboard'
    )

@app.route('/admin/inquiries')
@login_required
def admin_inquiries():
    status_filter = request.args.get('status', 'All')
    search_query = request.args.get('q', '').strip()

    inquiries = database.get_all_inquiries(status_filter=status_filter, search_query=search_query)
    stats = database.get_inquiry_stats()

    # Preload messages for all displayed inquiries to populate modals
    inquiry_messages_map = {}
    for inq in inquiries:
        inquiry_messages_map[inq['id']] = database.get_inquiry_messages(inq['id'])

    return render_template(
        'admin/inquiries.html',
        inquiries=inquiries,
        inquiry_messages_map=inquiry_messages_map,
        stats=stats,
        current_status=status_filter,
        search_query=search_query,
        active_tab='inquiries'
    )

@app.route('/admin/inquiries/send-message/<int:inquiry_id>', methods=['POST'])
@login_required
def admin_send_message(inquiry_id):
    inquiry = database.get_inquiry(inquiry_id)
    if not inquiry:
        flash('Inquiry not found.', 'danger')
        return redirect(url_for('admin_inquiries'))

    subject = request.form.get('subject', '').strip()
    message_body = request.form.get('message', '').strip()
    recipient_email = request.form.get('recipient_email', '').strip() or (inquiry['email'] or '').strip()
    update_status = request.form.get('update_status')

    if not message_body:
        flash('Message body cannot be empty.', 'danger')
        return redirect(request.referrer or url_for('admin_inquiries'))

    if not recipient_email:
        flash('Customer email address is required to send this message.', 'danger')
        return redirect(request.referrer or url_for('admin_inquiries'))

    # Update recipient email in inquiry record if previously blank
    if not inquiry['email'] and recipient_email:
        database.update_inquiry_email(inquiry_id, recipient_email)
        inquiry = database.get_inquiry(inquiry_id)

    # Send the email via email service safely
    try:
        success, info_msg, email_status = email_service.send_inquiry_reply(
            inquiry=inquiry,
            subject=subject or f"Regarding your inquiry #{inquiry_id} - AM Developers",
            message_text=message_body,
            base_url=request.host_url
        )
    except Exception as e:
        print(f"[ADMIN SEND MESSAGE ERROR] Exception in send_inquiry_reply: {e}")
        success, info_msg, email_status = False, f"Email delivery failed: {e}", "failed"

    # Store the message in database so it is visible to the customer and admin
    database.add_inquiry_message(
        inquiry_id=inquiry_id,
        sender='admin',
        sender_name='AM Developers Founder Team',
        recipient_email=recipient_email,
        subject=subject,
        message=message_body,
        sent_via_email=(1 if success else 0),
        email_status=email_status
    )

    # Update inquiry status if requested or if it was 'New'
    if update_status:
        database.update_inquiry_status(inquiry_id, update_status)
    elif inquiry['status'] == 'New':
        database.update_inquiry_status(inquiry_id, 'Contacted')

    if email_service.is_smtp_configured():
        if success:
            flash(f'Email delivered to {recipient_email} and saved to customer tracking portal!', 'success')
        else:
            flash(f'Message saved to portal, but email delivery to {recipient_email} failed: {info_msg}', 'warning')
    else:
        flash(f'Message saved to inquiry portal & thread! (Notice: Real email was not delivered because SMTP server is not configured in .env).', 'warning')

    return redirect(request.referrer or url_for('admin_inquiries'))

@app.route('/admin/inquiries/update-status/<int:inquiry_id>', methods=['POST'])
@login_required
def admin_update_inquiry_status(inquiry_id):
    new_status = request.form.get('status')
    if new_status in ['New', 'Contacted', 'Converted', 'Closed']:
        database.update_inquiry_status(inquiry_id, new_status)
        flash(f'Inquiry #{inquiry_id} status updated to "{new_status}".', 'success')
    return redirect(request.referrer or url_for('admin_inquiries'))

@app.route('/admin/inquiries/delete/<int:inquiry_id>', methods=['POST'])
@login_required
def admin_delete_inquiry(inquiry_id):
    database.delete_inquiry(inquiry_id)
    flash(f'Inquiry #{inquiry_id} removed.', 'info')
    return redirect(request.referrer or url_for('admin_inquiries'))

@app.route('/admin/projects', methods=['GET', 'POST'])
@login_required
def admin_projects():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        category = request.form.get('category', 'Business').strip()
        subtitle = request.form.get('subtitle', '').strip()
        description = request.form.get('description', '').strip()
        client = request.form.get('client', '').strip()
        tags = request.form.get('tags', '').strip()
        image_url = request.form.get('image_url', '/static/images/project-star-bakery.svg').strip()
        live_url = request.form.get('live_url', '').strip()
        featured = 1 if request.form.get('featured') else 0

        if title and description:
            database.add_project(title, category, subtitle, description, client, tags, image_url, live_url, featured)
            flash(f'Project "{title}" added to portfolio successfully!', 'success')
            return redirect(url_for('admin_projects'))
        else:
            flash('Project title and description are required.', 'danger')

    projects = database.get_all_projects()
    return render_template('admin/projects.html', projects=projects, active_tab='projects')

@app.route('/admin/projects/edit/<int:project_id>', methods=['POST'])
@login_required
def admin_edit_project(project_id):
    title = request.form.get('title', '').strip()
    category = request.form.get('category', 'Business').strip()
    subtitle = request.form.get('subtitle', '').strip()
    description = request.form.get('description', '').strip()
    client = request.form.get('client', '').strip()
    tags = request.form.get('tags', '').strip()
    image_url = request.form.get('image_url', '').strip()
    live_url = request.form.get('live_url', '').strip()
    featured = 1 if request.form.get('featured') else 0

    database.update_project(project_id, title, category, subtitle, description, client, tags, image_url, live_url, featured)
    flash(f'Project "{title}" updated successfully!', 'success')
    return redirect(url_for('admin_projects'))

@app.route('/admin/projects/delete/<int:project_id>', methods=['POST'])
@login_required
def admin_delete_project(project_id):
    database.delete_project(project_id)
    flash(f'Project #{project_id} deleted successfully.', 'info')
    return redirect(url_for('admin_projects'))


# ==========================================
# AI WEBSITE ASSISTANT API & ADMIN CONSOLE
# ==========================================

def _parse_json_field(raw_val, default):
    if not raw_val:
        return default
    try:
        return json.loads(raw_val)
    except Exception:
        return default


@app.route('/api/assistant/history', methods=['GET'])
def api_assistant_history():
    session_token = (request.args.get('session_token') or '').strip()
    page_context = (request.args.get('page_context') or '/').strip()

    if not session_token:
        session_token = uuid.uuid4().hex

    sess = database.get_or_create_assistant_session(session_token, page_context=page_context)
    rows = database.get_assistant_messages(sess['id'])

    if not rows:
        welcome = assistant_service.get_welcome_payload(page_context)
        database.add_assistant_message(
            session_id=sess['id'],
            role='assistant',
            content=welcome['reply'],
            intent=welcome['intent'],
            engine_mode=welcome['engine_mode'],
            cards_json=json.dumps(welcome['cards']),
            quick_replies_json=json.dumps(welcome['quick_replies']),
        )
        rows = database.get_assistant_messages(sess['id'])

    messages = [
        {
            'id': r['id'],
            'role': r['role'],
            'content': r['content'],
            'intent': r.get('intent'),
            'engine_mode': r.get('engine_mode') or 'built-in',
            'cards': _parse_json_field(r.get('cards_json'), []),
            'quick_replies': _parse_json_field(r.get('quick_replies_json'), []),
            'created_at': r.get('created_at'),
        }
        for r in rows
    ]

    return jsonify({
        'status': 'success',
        'session_token': sess['session_token'],
        'engine_mode': assistant_service.get_active_ai_mode(),
        'inquiry_id': sess.get('inquiry_id'),
        'messages': messages,
    })


@app.route('/api/assistant/chat', methods=['POST'])
def api_assistant_chat():
    data = request.get_json(silent=True) or {}
    message = (data.get('message') or '').strip()
    session_token = (data.get('session_token') or '').strip() or uuid.uuid4().hex
    page_context = (data.get('page_context') or '/').strip()

    if not message:
        return jsonify({'status': 'error', 'message': 'Message cannot be empty.'}), 400
    if len(message) > 2000:
        message = message[:2000]

    sess = database.get_or_create_assistant_session(session_token, page_context=page_context)
    result = assistant_service.generate_assistant_reply(sess, message, page_context=page_context)

    return jsonify({
        'status': 'success',
        'session_token': sess['session_token'],
        'reply': result['reply'],
        'intent': result.get('intent', 'general'),
        'engine_mode': result.get('engine_mode', 'built-in'),
        'quick_replies': result.get('quick_replies', []),
        'cards': result.get('cards', []),
        'lead_created': result.get('lead_created'),
    })


@app.route('/api/assistant/reset', methods=['POST'])
def api_assistant_reset():
    data = request.get_json(silent=True) or {}
    page_context = (data.get('page_context') or '/').strip()
    new_token = uuid.uuid4().hex
    sess = database.get_or_create_assistant_session(new_token, page_context=page_context)
    welcome = assistant_service.get_welcome_payload(page_context)

    database.add_assistant_message(
        session_id=sess['id'],
        role='assistant',
        content=welcome['reply'],
        intent=welcome['intent'],
        engine_mode=welcome['engine_mode'],
        cards_json=json.dumps(welcome['cards']),
        quick_replies_json=json.dumps(welcome['quick_replies']),
    )

    return jsonify({
        'status': 'success',
        'session_token': new_token,
        'engine_mode': welcome['engine_mode'],
        'messages': [
            {
                'role': 'assistant',
                'content': welcome['reply'],
                'intent': welcome['intent'],
                'engine_mode': welcome['engine_mode'],
                'cards': welcome['cards'],
                'quick_replies': welcome['quick_replies'],
            }
        ],
    })


@app.route('/api/assistant/submit-lead', methods=['POST'])
def api_assistant_submit_lead():
    data = request.get_json(silent=True) or {}
    session_token = (data.get('session_token') or '').strip() or uuid.uuid4().hex
    page_context = (data.get('page_context') or '/').strip()
    name = (data.get('name') or '').strip()
    phone = (data.get('phone') or '').strip()
    email = (data.get('email') or '').strip()
    service = (data.get('service') or 'Website Consultation').strip()
    budget = (data.get('budget') or 'Flexible').strip()
    notes = (data.get('notes') or 'Submitted via AM AI Website Assistant form').strip()

    if not name or not phone:
        return jsonify({'status': 'error', 'message': 'Please provide your name and phone number.'}), 400

    sess = database.get_or_create_assistant_session(session_token, page_context=page_context)
    inquiry_id = assistant_service.create_lead_from_chat(
        session_row=sess,
        name=name,
        phone=phone,
        email=email,
        service=service,
        budget=budget,
        message=notes,
    )

    track_url = url_for('track_inquiry', inquiry_id=inquiry_id)
    wa_url = assistant_service.build_whatsapp_url(
        f"Hi AM Developers! I just submitted Inquiry #{inquiry_id} ({service}) via the website AI Assistant."
    )
    confirm_text = (
        f"Thank you, **{name}**! 🎉 Your inquiry **#{inquiry_id}** has been saved.\n\n"
        f"• **Service:** {service}\n"
        f"• **Phone:** {phone}\n"
        f"• **Response Time:** Typically under 10 minutes!"
    )
    cards = [
        {
            'type': 'inquiry_status',
            'id': inquiry_id,
            'name': name,
            'service': service,
            'budget': budget,
            'status': 'New',
            'message_count': 0,
            'cta_label': f'Track Inquiry #{inquiry_id}',
            'cta_url': track_url,
            'wa_url': wa_url,
        }
    ]
    quick_replies = ['📁 Show Portfolio', '💰 Pricing Packages', '🧮 Estimate Another Project']

    database.add_assistant_message(
        session_id=sess['id'],
        role='assistant',
        content=confirm_text,
        intent='lead_created',
        engine_mode=assistant_service.get_active_ai_mode(),
        cards_json=json.dumps(cards),
        quick_replies_json=json.dumps(quick_replies),
    )

    return jsonify({
        'status': 'success',
        'session_token': sess['session_token'],
        'inquiry_id': inquiry_id,
        'track_url': track_url,
        'reply': confirm_text,
        'cards': cards,
        'quick_replies': quick_replies,
    })


@app.route('/admin/assistant')
@login_required
def admin_assistant():
    sessions_list = database.get_all_assistant_sessions(limit=50)
    assistant_stats = database.get_assistant_stats()
    selected_id = request.args.get('session_id', type=int)

    if not selected_id and sessions_list:
        selected_id = sessions_list[0]['id']

    selected_session = None
    selected_messages = []
    for s in sessions_list:
        if s['id'] == selected_id:
            selected_session = s
            break
    if selected_session:
        selected_messages = database.get_assistant_messages(selected_session['id'])

    return render_template(
        'admin/assistant.html',
        sessions=sessions_list,
        selected_session=selected_session,
        selected_messages=selected_messages,
        assistant_stats=assistant_stats,
        active_ai_mode=assistant_service.get_active_ai_mode(),
        active_tab='assistant',
    )


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
