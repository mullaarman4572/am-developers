import os
from datetime import date, datetime
import pyodbc
from dotenv import load_dotenv
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

MSSQL_SERVER = os.environ.get('MSSQL_SERVER', r'DESKTOP-VGRC3QS\SQLEXPRESS').strip()
MSSQL_DATABASE = os.environ.get('MSSQL_DATABASE', 'AM developers').strip()
MSSQL_DRIVER = os.environ.get('MSSQL_DRIVER', 'ODBC Driver 17 for SQL Server').strip()
MSSQL_TRUSTED_CONNECTION = os.environ.get('MSSQL_TRUSTED_CONNECTION', 'yes').strip()
MSSQL_USER = os.environ.get('MSSQL_USER', '').strip()
MSSQL_PASSWORD = os.environ.get('MSSQL_PASSWORD', '').strip()


class DbRow(dict):
    """Dictionary-like row supporting both row['col'] and row.col access."""

    def __getattr__(self, item):
        try:
            return self[item]
        except KeyError as exc:
            raise AttributeError(item) from exc


def _format_value(val):
    if isinstance(val, datetime):
        return val.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(val, date):
        return val.strftime('%Y-%m-%d')
    return val


def _row_to_dict(cursor, row):
    if row is None:
        return None
    columns = [col[0] for col in cursor.description]
    return DbRow((col, _format_value(val)) for col, val in zip(columns, row))


def _rows_to_dicts(cursor, rows):
    columns = [col[0] for col in cursor.description]
    return [DbRow((col, _format_value(val)) for col, val in zip(columns, row)) for row in rows]


def get_connection_string():
    """Builds the ODBC connection string for SQL Server."""
    parts = [
        f"DRIVER={{{MSSQL_DRIVER}}}",
        f"SERVER={MSSQL_SERVER}",
        f"DATABASE={MSSQL_DATABASE}",
    ]
    if MSSQL_TRUSTED_CONNECTION.lower() in ('yes', 'true', '1') or not MSSQL_USER:
        parts.append("Trusted_Connection=yes")
    else:
        parts.append(f"UID={MSSQL_USER}")
        parts.append(f"PWD={MSSQL_PASSWORD}")
    parts.append("TrustServerCertificate=yes")
    return ";".join(parts) + ";"


def get_db_connection():
    """Returns a pyodbc connection to the SQL Server database."""
    return pyodbc.connect(get_connection_string())


def create_tables():
    """Creates all required tables in SQL Server if they do not exist."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Admins table for Admin Console authentication
    cursor.execute('''
        IF OBJECT_ID(N'dbo.admins', N'U') IS NULL
        CREATE TABLE dbo.admins (
            id INT IDENTITY(1,1) PRIMARY KEY,
            username NVARCHAR(100) NOT NULL UNIQUE,
            password_hash NVARCHAR(255) NOT NULL,
            full_name NVARCHAR(150) NULL,
            email NVARCHAR(150) NULL,
            role NVARCHAR(50) NOT NULL DEFAULT 'admin',
            is_active BIT NOT NULL DEFAULT 1,
            last_login DATETIME2 NULL,
            created_at DATETIME2 NOT NULL DEFAULT GETDATE()
        )
    ''')

    # Inquiries table
    cursor.execute('''
        IF OBJECT_ID(N'dbo.inquiries', N'U') IS NULL
        CREATE TABLE dbo.inquiries (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(150) NOT NULL,
            email NVARCHAR(150) NULL,
            phone NVARCHAR(50) NOT NULL,
            service NVARCHAR(150) NULL,
            budget NVARCHAR(100) NULL,
            message NVARCHAR(MAX) NULL,
            source NVARCHAR(100) DEFAULT 'Contact Form',
            status NVARCHAR(50) DEFAULT 'New',
            created_at DATETIME2 NOT NULL DEFAULT GETDATE()
        )
    ''')

    # Inquiry messages table (for email communication & customer-visible thread)
    cursor.execute('''
        IF OBJECT_ID(N'dbo.inquiry_messages', N'U') IS NULL
        CREATE TABLE dbo.inquiry_messages (
            id INT IDENTITY(1,1) PRIMARY KEY,
            inquiry_id INT NOT NULL,
            sender NVARCHAR(50) NOT NULL,
            sender_name NVARCHAR(150) NULL,
            recipient_email NVARCHAR(150) NULL,
            subject NVARCHAR(255) NULL,
            message NVARCHAR(MAX) NOT NULL,
            sent_via_email BIT NOT NULL DEFAULT 0,
            email_status NVARCHAR(50) DEFAULT 'sent',
            created_at DATETIME2 NOT NULL DEFAULT GETDATE(),
            CONSTRAINT FK_inquiry_messages_inquiry FOREIGN KEY (inquiry_id)
                REFERENCES dbo.inquiries(id) ON DELETE CASCADE
        )
    ''')

    # Projects table
    cursor.execute('''
        IF OBJECT_ID(N'dbo.projects', N'U') IS NULL
        CREATE TABLE dbo.projects (
            id INT IDENTITY(1,1) PRIMARY KEY,
            title NVARCHAR(200) NOT NULL,
            category NVARCHAR(100) NOT NULL,
            subtitle NVARCHAR(255) NULL,
            description NVARCHAR(MAX) NOT NULL,
            client NVARCHAR(150) NULL,
            tags NVARCHAR(500) NULL,
            image_url NVARCHAR(500) NULL,
            live_url NVARCHAR(500) NULL,
            featured BIT NOT NULL DEFAULT 1,
            created_at DATETIME2 NOT NULL DEFAULT GETDATE()
        )
    ''')

    # AI Website Assistant Sessions
    cursor.execute('''
        IF OBJECT_ID(N'dbo.assistant_sessions', N'U') IS NULL
        CREATE TABLE dbo.assistant_sessions (
            id INT IDENTITY(1,1) PRIMARY KEY,
            session_token NVARCHAR(100) NOT NULL UNIQUE,
            visitor_name NVARCHAR(150) NULL,
            visitor_phone NVARCHAR(50) NULL,
            visitor_email NVARCHAR(150) NULL,
            inquiry_id INT NULL,
            page_context NVARCHAR(255) NULL,
            state_json NVARCHAR(MAX) NULL,
            message_count INT NOT NULL DEFAULT 0,
            created_at DATETIME2 NOT NULL DEFAULT GETDATE(),
            updated_at DATETIME2 NOT NULL DEFAULT GETDATE()
        )
    ''')

    # AI Website Assistant Messages
    cursor.execute('''
        IF OBJECT_ID(N'dbo.assistant_messages', N'U') IS NULL
        CREATE TABLE dbo.assistant_messages (
            id INT IDENTITY(1,1) PRIMARY KEY,
            session_id INT NOT NULL,
            role NVARCHAR(20) NOT NULL,
            content NVARCHAR(MAX) NOT NULL,
            intent NVARCHAR(100) NULL,
            engine_mode NVARCHAR(50) NULL DEFAULT 'built-in',
            cards_json NVARCHAR(MAX) NULL,
            quick_replies_json NVARCHAR(MAX) NULL,
            created_at DATETIME2 NOT NULL DEFAULT GETDATE(),
            CONSTRAINT FK_assistant_messages_session FOREIGN KEY (session_id)
                REFERENCES dbo.assistant_sessions(id) ON DELETE CASCADE
        )
    ''')

    conn.commit()
    conn.close()


def init_db():
    """Ensures tables exist and seeds default admin and sample records if empty."""
    create_tables()

    conn = get_db_connection()
    cursor = conn.cursor()

    # Seed default admin user from environment if admins table is empty
    cursor.execute('SELECT COUNT(*) FROM dbo.admins')
    admin_count = cursor.fetchone()[0]
    if admin_count == 0:
        default_username = os.environ.get('ADMIN_USER', 'admin').strip() or 'admin'
        default_password = os.environ.get('ADMIN_PASS', 'amdevs@2026')
        password_hash = generate_password_hash(default_password)
        cursor.execute('''
            INSERT INTO dbo.admins (username, password_hash, full_name, email, role, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        ''', (
            default_username,
            password_hash,
            'AM Developers Admin',
            'contact@amdevelopers.in',
            'superadmin'
        ))
        conn.commit()

    # Seed initial projects if table is empty
    cursor.execute('SELECT COUNT(*) FROM dbo.projects')
    count = cursor.fetchone()[0]
    if count == 0:
        seed_projects = [
            (
                "Star Bakery",
                "E-Commerce",
                "Artisan Bakery Online Ordering Platform",
                "Modern, high-converting online bakery storefront featuring custom cake ordering, real-time WhatsApp order alerts, interactive menu catalog, and responsive checkout for sweet cravings.",
                "Star Bakery & Confectionery",
                "E-Commerce, WhatsApp Ordering, Fast Load, UI/UX Design",
                "/static/images/project-star-bakery.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20loved%20the%20Star%20Bakery%20project!",
                1
            ),
            (
                "Evolve Fitness",
                "Business",
                "Premium Gym & Fitness Club Portal",
                "High-energy website built for a premier fitness center. Includes interactive class schedules, membership pricing tiers, trainer profiles, BMI calculator, and instant free-trial pass booking via WhatsApp.",
                "Evolve Fitness Hub",
                "Gym Website, Membership Funnel, Lead Capture, Mobile First",
                "/static/images/project-evolve-fitness.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20loved%20the%20Evolve%20Fitness%20project!",
                1
            ),
            (
                "QR Generator Suite",
                "Web App",
                "Dynamic Business & UPI QR Code Generator",
                "Lightweight yet powerful web utility for businesses to generate custom branded QR codes for UPI payments, Wi-Fi access, digital menus, and business vCards with high-resolution download.",
                "AM Internal Labs",
                "Python Tool, QR Codes, Real-time Canvas, SVG Export",
                "/static/images/project-qr-generator.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20want%20to%20know%20more%20about%20the%20QR%20Generator!",
                1
            ),
            (
                "Nexus Tech Solutions",
                "Business",
                "B2B IT Consulting & Cloud Agency",
                "Sleek corporate identity website with service showcases, interactive quote estimator, client case studies, and automated lead capture funnel designed for high enterprise trust.",
                "Nexus Tech Global",
                "Corporate Website, Dark Mode, Lead Automation, SEO",
                "/static/images/project-nexus-tech.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20need%20a%20corporate%20website%20like%20Nexus%20Tech",
                1
            ),
            (
                "Urban Bistro Cafe",
                "Business",
                "Digital Food Menu & Table Reservation",
                "Contactless digital dining menu with QR scan support, table reservation scheduler, daily chef specials, and Instagram gallery integration.",
                "Urban Bistro",
                "Restaurant Web, QR Menu, Booking System, Mobile Optimized",
                "/static/images/project-urban-bistro.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20need%20a%20restaurant%20website%20like%20Urban%20Bistro",
                0
            ),
            (
                "SwiftDeliver Logistics",
                "Web App",
                "Parcel Tracking & Fleet Management MVP",
                "Custom web portal for tracking courier shipments in real-time, rate calculator, client dashboard, and automated WhatsApp delivery updates.",
                "SwiftDeliver Logistics",
                "Custom Web App, Tracking System, SQL Server Backend, Admin Panel",
                "/static/images/project-swift-deliver.svg",
                "https://wa.me/918971987220?text=Hi%20AM%20Developers,%20I%20need%20a%20custom%20web%20application",
                0
            )
        ]
        cursor.executemany('''
            INSERT INTO dbo.projects (title, category, subtitle, description, client, tags, image_url, live_url, featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_projects)
        conn.commit()

    # Seed sample inquiries if empty for initial admin showcase
    cursor.execute('SELECT COUNT(*) FROM dbo.inquiries')
    inq_count = cursor.fetchone()[0]
    if inq_count == 0:
        seed_inquiries = [
            (
                "Rajesh Sharma",
                "rajesh.sharma@gmail.com",
                "9845012345",
                "Business Website (5 Pages)",
                "₹4,999",
                "Need a modern portfolio website for our accounting consultancy firm with WhatsApp chat and contact form.",
                "Cost Calculator",
                "New"
            ),
            (
                "Priya Nair",
                "priya.nair@craftstore.in",
                "9876543210",
                "E-Commerce Website",
                "₹9,999",
                "Looking to take our handmade jewelry store online with online payments and WhatsApp order notifications.",
                "Contact Page",
                "Contacted"
            ),
            (
                "Anand Kulkarni",
                "anand@fitnesspro.com",
                "8861234567",
                "Custom Web Application",
                "₹14,999",
                "Need a gym member attendance and payment tracker with an admin dashboard.",
                "Hero CTA",
                "Converted"
            )
        ]
        cursor.executemany('''
            INSERT INTO dbo.inquiries (name, email, phone, service, budget, message, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_inquiries)
        conn.commit()

    # Seed initial sample messages for demonstration if empty
    cursor.execute('SELECT COUNT(*) FROM dbo.inquiry_messages')
    msg_count = cursor.fetchone()[0]
    if msg_count == 0:
        cursor.execute("SELECT TOP 1 id FROM dbo.inquiries WHERE email = 'priya.nair@craftstore.in'")
        priya_row = cursor.fetchone()
        if priya_row:
            priya_id = priya_row[0]
            cursor.execute('''
                INSERT INTO dbo.inquiry_messages (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
                VALUES (?, 'admin', 'AM Developers Founder Team', 'priya.nair@craftstore.in', 'Re: E-Commerce Website for Handmade Jewelry', ?, 1, 'sent')
            ''', (priya_id, "Hello Priya! Thank you for inquiring about your handmade jewelry online store. We've reviewed your requirements and can include UPI/Razorpay payment gateway, WhatsApp direct checkout, and product catalog upload for ₹9,999 within 6-7 business days. Would you be free for a 10-minute discovery call today?"))

        cursor.execute("SELECT TOP 1 id FROM dbo.inquiries WHERE email = 'anand@fitnesspro.com'")
        anand_row = cursor.fetchone()
        if anand_row:
            anand_id = anand_row[0]
            cursor.execute('''
                INSERT INTO dbo.inquiry_messages (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
                VALUES (?, 'admin', 'AM Developers Founder Team', 'anand@fitnesspro.com', 'AM Developers: Gym Member Attendance App Scope & Next Steps', ?, 1, 'sent')
            ''', (anand_id, "Hi Anand, we've prepared an initial technical scope document for your gym attendance & payment tracking web app. Our team can build this with a clean admin dashboard, SMS/WhatsApp renewal alerts, and role-based trainer access. Let us know when we can review the demo wireframes with you."))

        conn.commit()

    conn.close()


# Admins CRUD & Authentication
def get_admin_by_username(username):
    """Fetches a single admin record by username."""
    if not username:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM dbo.admins WHERE username = ?', (username.strip(),))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def verify_admin_credentials(username, password):
    """Verifies admin username & password against dbo.admins and updates last_login."""
    if not username or not password:
        return None

    admin = get_admin_by_username(username)
    if not admin or not admin.get('is_active'):
        return None

    if not check_password_hash(admin['password_hash'], password):
        return None

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE dbo.admins SET last_login = GETDATE() WHERE id = ?', (admin['id'],))
    conn.commit()
    conn.close()
    return admin


def create_admin(username, password, full_name=None, email=None, role='admin'):
    """Creates a new admin account in dbo.admins with a hashed password."""
    conn = get_db_connection()
    cursor = conn.cursor()
    password_hash = generate_password_hash(password)
    cursor.execute('''
        INSERT INTO dbo.admins (username, password_hash, full_name, email, role, is_active)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, 1)
    ''', (username.strip(), password_hash, full_name, email, role))
    admin_id = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return admin_id


def update_admin_password(username, new_password):
    """Updates an admin user's password hash."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE dbo.admins SET password_hash = ? WHERE username = ?',
        (generate_password_hash(new_password), username.strip())
    )
    conn.commit()
    conn.close()


def get_all_admins():
    """Lists all admin accounts without exposing password hashes."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT id, username, full_name, email, role, is_active, last_login, created_at
        FROM dbo.admins
        ORDER BY id ASC
    ''')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


# Inquiries CRUD
def add_inquiry(name, email, phone, service, budget, message, source='Contact Form'):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO dbo.inquiries (name, email, phone, service, budget, message, source, status)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, ?, ?, 'New')
    ''', (name, email, phone, service, budget, message, source))
    inquiry_id = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return inquiry_id


def update_inquiry_email(inquiry_id, email):
    """Updates the customer email on an existing inquiry."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE dbo.inquiries SET email = ? WHERE id = ?', (email, inquiry_id))
    conn.commit()
    conn.close()


def get_all_inquiries(status_filter=None, search_query=None):
    """
    Retrieves all inquiries, optionally filtered by status and/or search term.
    Includes message_count and last_message_at for each inquiry.
    """
    conn = get_db_connection()
    cursor = conn.cursor()

    query = '''
        SELECT i.*,
               (SELECT COUNT(*) FROM dbo.inquiry_messages m WHERE m.inquiry_id = i.id) AS message_count,
               (SELECT MAX(created_at) FROM dbo.inquiry_messages m WHERE m.inquiry_id = i.id) AS last_message_at
        FROM dbo.inquiries i
        WHERE 1=1
    '''
    params = []

    if status_filter and status_filter != 'All':
        query += ' AND i.status = ?'
        params.append(status_filter)

    if search_query and search_query.strip():
        q = f"%{search_query.strip()}%"
        query += ' AND (i.name LIKE ? OR i.email LIKE ? OR i.phone LIKE ? OR i.service LIKE ? OR i.message LIKE ? OR CAST(i.id AS NVARCHAR(20)) LIKE ?)'
        params.extend([q, q, q, q, q, q])

    query += ' ORDER BY i.id DESC'
    cursor.execute(query, params)
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_inquiry(inquiry_id):
    """Retrieves a single inquiry with message count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT i.*,
               (SELECT COUNT(*) FROM dbo.inquiry_messages m WHERE m.inquiry_id = i.id) AS message_count
        FROM dbo.inquiries i
        WHERE i.id = ?
    ''', (inquiry_id,))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def get_inquiries_by_search(query_str):
    """Customer portal lookup: finds inquiries by email, phone number, or inquiry ID."""
    conn = get_db_connection()
    cursor = conn.cursor()
    q = query_str.strip()
    cursor.execute('''
        SELECT i.*,
               (SELECT COUNT(*) FROM dbo.inquiry_messages m WHERE m.inquiry_id = i.id) AS message_count,
               (SELECT MAX(created_at) FROM dbo.inquiry_messages m WHERE m.inquiry_id = i.id) AS last_message_at
        FROM dbo.inquiries i
        WHERE LOWER(i.email) = LOWER(?)
           OR i.phone LIKE ?
           OR CAST(i.id AS NVARCHAR(20)) = ?
        ORDER BY i.id DESC
    ''', (q, f"%{q}%", q))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def update_inquiry_status(inquiry_id, new_status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE dbo.inquiries SET status = ? WHERE id = ?', (new_status, inquiry_id))
    conn.commit()
    conn.close()


def delete_inquiry(inquiry_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM dbo.inquiry_messages WHERE inquiry_id = ?', (inquiry_id,))
    cursor.execute('DELETE FROM dbo.inquiries WHERE id = ?', (inquiry_id,))
    conn.commit()
    conn.close()


def get_inquiry_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM dbo.inquiries')
    total = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM dbo.inquiries WHERE status = 'New'")
    new_count = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM dbo.inquiries WHERE status = 'Contacted'")
    contacted = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM dbo.inquiries WHERE status = 'Converted'")
    converted = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM dbo.inquiries WHERE status = 'Closed'")
    closed = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM dbo.projects')
    projects_count = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM dbo.inquiry_messages')
    messages_count = cursor.fetchone()[0]
    conn.close()
    return {
        'total': total,
        'new': new_count,
        'contacted': contacted,
        'converted': converted,
        'closed': closed,
        'projects': projects_count,
        'messages': messages_count
    }


# Inquiry Messages CRUD
def add_inquiry_message(inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email=0, email_status='sent'):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO dbo.inquiry_messages (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (inquiry_id, sender, sender_name, recipient_email, subject, message, 1 if sent_via_email else 0, email_status))
    msg_id = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return msg_id


def get_inquiry_messages(inquiry_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM dbo.inquiry_messages
        WHERE inquiry_id = ?
        ORDER BY id ASC
    ''', (inquiry_id,))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


# Projects CRUD
def get_all_projects(category=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if category and category != 'All':
        cursor.execute('SELECT * FROM dbo.projects WHERE category = ? ORDER BY id DESC', (category,))
    else:
        cursor.execute('SELECT * FROM dbo.projects ORDER BY id DESC')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_featured_projects():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM dbo.projects WHERE featured = 1 ORDER BY id ASC')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM dbo.projects WHERE id = ?', (project_id,))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def add_project(title, category, subtitle, description, client, tags, image_url, live_url, featured=1):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO dbo.projects (title, category, subtitle, description, client, tags, image_url, live_url, featured)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (title, category, subtitle, description, client, tags, image_url, live_url, 1 if featured else 0))
    project_id = cursor.fetchone()[0]
    conn.commit()
    conn.close()
    return project_id


def update_project(project_id, title, category, subtitle, description, client, tags, image_url, live_url, featured):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE dbo.projects
        SET title = ?, category = ?, subtitle = ?, description = ?, client = ?, tags = ?, image_url = ?, live_url = ?, featured = ?
        WHERE id = ?
    ''', (title, category, subtitle, description, client, tags, image_url, live_url, 1 if featured else 0, project_id))
    conn.commit()
    conn.close()


def delete_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM dbo.projects WHERE id = ?', (project_id,))
    conn.commit()
    conn.close()


# AI Assistant Sessions & Messages CRUD
def get_assistant_session_by_token(session_token):
    """Fetches an AI assistant session by its client session_token."""
    if not session_token:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM dbo.assistant_sessions WHERE session_token = ?', (session_token.strip(),))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def get_or_create_assistant_session(session_token, page_context='/'):
    """Retrieves an existing AI assistant session or creates a new one."""
    existing = get_assistant_session_by_token(session_token)
    if existing:
        if page_context and page_context != existing.get('page_context'):
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                'UPDATE dbo.assistant_sessions SET page_context = ?, updated_at = GETDATE() WHERE id = ?',
                (page_context[:255], existing['id'])
            )
            conn.commit()
            conn.close()
            existing['page_context'] = page_context[:255]
        return existing

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO dbo.assistant_sessions (session_token, page_context, state_json, message_count)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, 0)
    ''', (session_token.strip(), (page_context or '/')[:255], '{}'))
    session_id = cursor.fetchone()[0]
    conn.commit()
    cursor.execute('SELECT * FROM dbo.assistant_sessions WHERE id = ?', (session_id,))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def update_assistant_session_state(session_id, state_json_str):
    """Persists conversation slot-filling state JSON for an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE dbo.assistant_sessions SET state_json = ?, updated_at = GETDATE() WHERE id = ?',
        (state_json_str, session_id)
    )
    conn.commit()
    conn.close()


def link_assistant_session_inquiry(session_id, inquiry_id, visitor_name=None, visitor_phone=None, visitor_email=None):
    """Associates a captured inquiry lead and visitor contact details with an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE dbo.assistant_sessions
        SET inquiry_id = ?,
            visitor_name = COALESCE(?, visitor_name),
            visitor_phone = COALESCE(?, visitor_phone),
            visitor_email = COALESCE(?, visitor_email),
            updated_at = GETDATE()
        WHERE id = ?
    ''', (inquiry_id, visitor_name, visitor_phone, visitor_email, session_id))
    conn.commit()
    conn.close()


def add_assistant_message(session_id, role, content, intent=None, engine_mode='built-in', cards_json=None, quick_replies_json=None):
    """Appends a chat turn to dbo.assistant_messages and increments session message_count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO dbo.assistant_messages (session_id, role, content, intent, engine_mode, cards_json, quick_replies_json)
        OUTPUT INSERTED.id
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (session_id, role, content, intent, engine_mode, cards_json, quick_replies_json))
    msg_id = cursor.fetchone()[0]
    cursor.execute(
        'UPDATE dbo.assistant_sessions SET message_count = message_count + 1, updated_at = GETDATE() WHERE id = ?',
        (session_id,)
    )
    conn.commit()
    conn.close()
    return msg_id


def get_assistant_messages(session_id, limit=100):
    """Returns chronological chat messages for an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT TOP (?) * FROM dbo.assistant_messages
        WHERE session_id = ?
        ORDER BY id ASC
    ''', (limit, session_id))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_all_assistant_sessions(limit=50):
    """Returns recent assistant chat sessions for the Admin Console."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT TOP (?) s.*,
               (SELECT TOP 1 m.content FROM dbo.assistant_messages m WHERE m.session_id = s.id AND m.role = 'user' ORDER BY m.id DESC) AS last_user_message,
               (SELECT TOP 1 m.intent FROM dbo.assistant_messages m WHERE m.session_id = s.id AND m.role = 'assistant' ORDER BY m.id DESC) AS last_intent
        FROM dbo.assistant_sessions s
        ORDER BY s.updated_at DESC, s.id DESC
    ''', (limit,))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_assistant_stats():
    """Returns aggregate metrics for the AI Website Assistant."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) FROM dbo.assistant_sessions')
    total_sessions = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM dbo.assistant_messages')
    total_messages = cursor.fetchone()[0]
    cursor.execute('SELECT COUNT(*) FROM dbo.assistant_sessions WHERE inquiry_id IS NOT NULL')
    leads_captured = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM dbo.inquiries WHERE source LIKE '%AI%'")
    ai_inquiries = cursor.fetchone()[0]
    conn.close()
    return {
        'sessions': total_sessions,
        'messages': total_messages,
        'leads_captured': leads_captured or ai_inquiries,
    }


if __name__ == '__main__':
    init_db()
    print("SQL Server database initialized successfully.")
