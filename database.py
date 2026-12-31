import os
import sqlite3
from datetime import date, datetime
from dotenv import load_dotenv
from werkzeug.security import check_password_hash, generate_password_hash

try:
    import pyodbc
except ImportError:
    pyodbc = None

load_dotenv()

DB_BACKEND = os.environ.get('DB_BACKEND', 'auto').strip().lower()
MSSQL_SERVER = os.environ.get('MSSQL_SERVER', r'DESKTOP-VGRC3QS\SQLEXPRESS').strip()
MSSQL_DATABASE = os.environ.get('MSSQL_DATABASE', 'AM developers').strip()
MSSQL_DRIVER = os.environ.get('MSSQL_DRIVER', 'ODBC Driver 17 for SQL Server').strip()
MSSQL_TRUSTED_CONNECTION = os.environ.get('MSSQL_TRUSTED_CONNECTION', 'yes').strip()
MSSQL_USER = os.environ.get('MSSQL_USER', '').strip()
MSSQL_PASSWORD = os.environ.get('MSSQL_PASSWORD', '').strip()
SQLITE_DB_PATH = os.environ.get(
    'SQLITE_DB_PATH',
    os.path.join(os.path.dirname(os.path.abspath(__file__)), 'database.db'),
).strip()

_ACTIVE_BACKEND = None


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


def _tbl(name):
    """Returns schema-qualified table name for SQL Server, plain name for SQLite."""
    return f"dbo.{name}" if get_db_backend() == 'mssql' else name


def _now_sql():
    return 'GETDATE()' if get_db_backend() == 'mssql' else 'CURRENT_TIMESTAMP'


def _cast_id_sql(col='i.id'):
    return f'CAST({col} AS NVARCHAR(20))' if get_db_backend() == 'mssql' else f'CAST({col} AS TEXT)'


def _insert_returning_id(cursor, sql_mssql, sql_sqlite, params):
    if get_db_backend() == 'mssql':
        cursor.execute(sql_mssql, params)
        return cursor.fetchone()[0]
    cursor.execute(sql_sqlite, params)
    return cursor.lastrowid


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


def _resolve_backend():
    """Determines whether to use SQL Server ('mssql') or SQLite ('sqlite')."""
    global _ACTIVE_BACKEND
    if _ACTIVE_BACKEND is not None:
        return _ACTIVE_BACKEND

    if DB_BACKEND == 'sqlite':
        _ACTIVE_BACKEND = 'sqlite'
        return _ACTIVE_BACKEND

    if DB_BACKEND == 'mssql':
        if pyodbc is None:
            raise RuntimeError("DB_BACKEND='mssql' requested, but 'pyodbc' is not installed.")
        _ACTIVE_BACKEND = 'mssql'
        return _ACTIVE_BACKEND

    # Auto mode: use SQL Server when pyodbc & host are available and reachable,
    # otherwise seamlessly fall back to local SQLite (e.g. Linux / Render deployment).
    if pyodbc is not None and MSSQL_SERVER:
        should_try_mssql = (os.name == 'nt') or bool(os.environ.get('MSSQL_SERVER', '').strip())
        if should_try_mssql:
            try:
                conn = pyodbc.connect(get_connection_string(), timeout=3)
                conn.close()
                _ACTIVE_BACKEND = 'mssql'
                return _ACTIVE_BACKEND
            except Exception as exc:
                print(f"[DATABASE] SQL Server unavailable ({exc}); falling back to SQLite at {SQLITE_DB_PATH}")

    _ACTIVE_BACKEND = 'sqlite'
    return _ACTIVE_BACKEND


def get_db_backend():
    """Returns the active database backend name: 'mssql' or 'sqlite'."""
    return _resolve_backend()


def get_db_connection():
    """Returns a database connection for the active backend (SQL Server or SQLite)."""
    if get_db_backend() == 'mssql':
        return pyodbc.connect(get_connection_string())

    db_dir = os.path.dirname(os.path.abspath(SQLITE_DB_PATH))
    if db_dir and not os.path.exists(db_dir):
        os.makedirs(db_dir, exist_ok=True)
    conn = sqlite3.connect(SQLITE_DB_PATH, timeout=15, check_same_thread=False)
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def _create_tables_mssql(cursor):
    """Creates all required tables in SQL Server if they do not exist."""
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

    cursor.execute('''
        IF OBJECT_ID(N'dbo.inquiries', N'U') IS NULL
        CREATE TABLE dbo.inquiries (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(150) NOT NULL,
            email NVARCHAR(150) NULL,
            phone NVARCHAR(50) NOT NULL,
            business_name NVARCHAR(150) NULL,
            service NVARCHAR(150) NULL,
            budget NVARCHAR(100) NULL,
            required_features NVARCHAR(500) NULL,
            message NVARCHAR(MAX) NULL,
            source NVARCHAR(100) DEFAULT 'Contact Form',
            status NVARCHAR(50) DEFAULT 'New',
            created_at DATETIME2 NOT NULL DEFAULT GETDATE()
        )
    ''')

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


def _create_tables_sqlite(cursor):
    """Creates all required tables in SQLite if they do not exist."""
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            role TEXT NOT NULL DEFAULT 'admin',
            is_active INTEGER NOT NULL DEFAULT 1,
            last_login TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT NOT NULL,
            business_name TEXT,
            service TEXT,
            budget TEXT,
            required_features TEXT,
            message TEXT,
            source TEXT DEFAULT 'Contact Form',
            status TEXT DEFAULT 'New',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS inquiry_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            inquiry_id INTEGER NOT NULL,
            sender TEXT NOT NULL,
            sender_name TEXT,
            recipient_email TEXT,
            subject TEXT,
            message TEXT NOT NULL,
            sent_via_email INTEGER NOT NULL DEFAULT 0,
            email_status TEXT DEFAULT 'sent',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (inquiry_id) REFERENCES inquiries(id) ON DELETE CASCADE
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            subtitle TEXT,
            description TEXT NOT NULL,
            client TEXT,
            tags TEXT,
            image_url TEXT,
            live_url TEXT,
            featured INTEGER NOT NULL DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS assistant_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_token TEXT NOT NULL UNIQUE,
            visitor_name TEXT,
            visitor_phone TEXT,
            visitor_email TEXT,
            inquiry_id INTEGER,
            page_context TEXT,
            state_json TEXT,
            message_count INTEGER NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS assistant_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            intent TEXT,
            engine_mode TEXT DEFAULT 'built-in',
            cards_json TEXT,
            quick_replies_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES assistant_sessions(id) ON DELETE CASCADE
        )
    ''')


def _ensure_schema_migrations(cursor):
    """Safely adds new optional columns to existing inquiries tables without data loss."""
    if get_db_backend() == 'mssql':
        cursor.execute('''
            IF COL_LENGTH('dbo.inquiries', 'business_name') IS NULL
                ALTER TABLE dbo.inquiries ADD business_name NVARCHAR(150) NULL;
        ''')
        cursor.execute('''
            IF COL_LENGTH('dbo.inquiries', 'required_features') IS NULL
                ALTER TABLE dbo.inquiries ADD required_features NVARCHAR(500) NULL;
        ''')
    else:
        cursor.execute('PRAGMA table_info(inquiries)')
        existing_cols = {row[1] for row in cursor.fetchall()}
        if 'business_name' not in existing_cols:
            cursor.execute('ALTER TABLE inquiries ADD COLUMN business_name TEXT')
        if 'required_features' not in existing_cols:
            cursor.execute('ALTER TABLE inquiries ADD COLUMN required_features TEXT')


def create_tables():
    """Creates all required tables if they do not exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if get_db_backend() == 'mssql':
        _create_tables_mssql(cursor)
    else:
        _create_tables_sqlite(cursor)
    _ensure_schema_migrations(cursor)
    conn.commit()
    conn.close()


def init_db():
    """Ensures tables exist and seeds default admin and sample records if empty."""
    backend = get_db_backend()
    print(f"[DATABASE] Active backend: {backend}")
    create_tables()

    conn = get_db_connection()
    cursor = conn.cursor()

    admins_t = _tbl('admins')
    projects_t = _tbl('projects')
    inquiries_t = _tbl('inquiries')
    messages_t = _tbl('inquiry_messages')

    # Seed default admin user from environment if admins table is empty
    cursor.execute(f'SELECT COUNT(*) FROM {admins_t}')
    admin_count = cursor.fetchone()[0]
    if admin_count == 0:
        default_username = os.environ.get('ADMIN_USER', 'admin').strip() or 'admin'
        default_password = os.environ.get('ADMIN_PASS', 'amdevs@2026')
        password_hash = generate_password_hash(default_password)
        cursor.execute(f'''
            INSERT INTO {admins_t} (username, password_hash, full_name, email, role, is_active)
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
    cursor.execute(f'SELECT COUNT(*) FROM {projects_t}')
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
        cursor.executemany(f'''
            INSERT INTO {projects_t} (title, category, subtitle, description, client, tags, image_url, live_url, featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_projects)
        conn.commit()

    # Seed sample inquiries if empty for initial admin showcase
    cursor.execute(f'SELECT COUNT(*) FROM {inquiries_t}')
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
        cursor.executemany(f'''
            INSERT INTO {inquiries_t} (name, email, phone, service, budget, message, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_inquiries)
        conn.commit()

    # Seed initial sample messages for demonstration if empty
    cursor.execute(f'SELECT COUNT(*) FROM {messages_t}')
    msg_count = cursor.fetchone()[0]
    if msg_count == 0:
        if backend == 'mssql':
            cursor.execute(f"SELECT TOP 1 id FROM {inquiries_t} WHERE email = 'priya.nair@craftstore.in'")
        else:
            cursor.execute(f"SELECT id FROM {inquiries_t} WHERE email = 'priya.nair@craftstore.in' LIMIT 1")
        priya_row = cursor.fetchone()
        if priya_row:
            priya_id = priya_row[0]
            cursor.execute(f'''
                INSERT INTO {messages_t} (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
                VALUES (?, 'admin', 'AM Developers Founder Team', 'priya.nair@craftstore.in', 'Re: E-Commerce Website for Handmade Jewelry', ?, 1, 'sent')
            ''', (priya_id, "Hello Priya! Thank you for inquiring about your handmade jewelry online store. We've reviewed your requirements and can include UPI/Razorpay payment gateway, WhatsApp direct checkout, and product catalog upload for ₹9,999 within 6-7 business days. Would you be free for a 10-minute discovery call today?"))

        if backend == 'mssql':
            cursor.execute(f"SELECT TOP 1 id FROM {inquiries_t} WHERE email = 'anand@fitnesspro.com'")
        else:
            cursor.execute(f"SELECT id FROM {inquiries_t} WHERE email = 'anand@fitnesspro.com' LIMIT 1")
        anand_row = cursor.fetchone()
        if anand_row:
            anand_id = anand_row[0]
            cursor.execute(f'''
                INSERT INTO {messages_t} (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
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
    cursor.execute(f'SELECT * FROM {_tbl("admins")} WHERE username = ?', (username.strip(),))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def verify_admin_credentials(username, password):
    """Verifies admin username & password against admins table and updates last_login."""
    if not username or not password:
        return None

    admin = get_admin_by_username(username)
    if not admin or not admin.get('is_active'):
        return None

    if not check_password_hash(admin['password_hash'], password):
        return None

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'UPDATE {_tbl("admins")} SET last_login = {_now_sql()} WHERE id = ?', (admin['id'],))
    conn.commit()
    conn.close()
    return admin


def create_admin(username, password, full_name=None, email=None, role='admin'):
    """Creates a new admin account with a hashed password."""
    conn = get_db_connection()
    cursor = conn.cursor()
    password_hash = generate_password_hash(password)
    params = (username.strip(), password_hash, full_name, email, role)
    admin_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.admins (username, password_hash, full_name, email, role, is_active)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, 1)
        ''',
        '''
            INSERT INTO admins (username, password_hash, full_name, email, role, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        ''',
        params,
    )
    conn.commit()
    conn.close()
    return admin_id


def update_admin_password(username, new_password):
    """Updates an admin user's password hash."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        f'UPDATE {_tbl("admins")} SET password_hash = ? WHERE username = ?',
        (generate_password_hash(new_password), username.strip())
    )
    conn.commit()
    conn.close()


def get_all_admins():
    """Lists all admin accounts without exposing password hashes."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'''
        SELECT id, username, full_name, email, role, is_active, last_login, created_at
        FROM {_tbl("admins")}
        ORDER BY id ASC
    ''')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


# Inquiries CRUD
def add_inquiry(name, email, phone, service, budget, message, source='Contact Form', business_name='', required_features=''):
    conn = get_db_connection()
    cursor = conn.cursor()
    params = (
        name,
        email,
        phone,
        (business_name or '').strip() or None,
        service,
        budget,
        (required_features or '').strip() or None,
        message,
        source,
    )
    inquiry_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.inquiries (name, email, phone, business_name, service, budget, required_features, message, source, status)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'New')
        ''',
        '''
            INSERT INTO inquiries (name, email, phone, business_name, service, budget, required_features, message, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'New')
        ''',
        params,
    )
    conn.commit()
    conn.close()
    return inquiry_id


def update_inquiry_email(inquiry_id, email):
    """Updates the customer email on an existing inquiry."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'UPDATE {_tbl("inquiries")} SET email = ? WHERE id = ?', (email, inquiry_id))
    conn.commit()
    conn.close()


def get_all_inquiries(status_filter=None, search_query=None):
    """
    Retrieves all inquiries, optionally filtered by status and/or search term.
    Includes message_count and last_message_at for each inquiry.
    """
    conn = get_db_connection()
    cursor = conn.cursor()
    inquiries_t = _tbl('inquiries')
    messages_t = _tbl('inquiry_messages')

    query = f'''
        SELECT i.*,
               (SELECT COUNT(*) FROM {messages_t} m WHERE m.inquiry_id = i.id) AS message_count,
               (SELECT MAX(created_at) FROM {messages_t} m WHERE m.inquiry_id = i.id) AS last_message_at
        FROM {inquiries_t} i
        WHERE 1=1
    '''
    params = []

    if status_filter and status_filter != 'All':
        query += ' AND i.status = ?'
        params.append(status_filter)

    if search_query and search_query.strip():
        q = f"%{search_query.strip()}%"
        query += (
            ' AND (i.name LIKE ? OR i.email LIKE ? OR i.phone LIKE ?'
            ' OR i.business_name LIKE ? OR i.required_features LIKE ?'
            f' OR i.service LIKE ? OR i.message LIKE ? OR {_cast_id_sql("i.id")} LIKE ?)'
        )
        params.extend([q, q, q, q, q, q, q, q])

    query += ' ORDER BY i.id DESC'
    cursor.execute(query, params)
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_inquiry(inquiry_id):
    """Retrieves a single inquiry with message count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'''
        SELECT i.*,
               (SELECT COUNT(*) FROM {_tbl("inquiry_messages")} m WHERE m.inquiry_id = i.id) AS message_count
        FROM {_tbl("inquiries")} i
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
    inquiries_t = _tbl('inquiries')
    messages_t = _tbl('inquiry_messages')
    cursor.execute(f'''
        SELECT i.*,
               (SELECT COUNT(*) FROM {messages_t} m WHERE m.inquiry_id = i.id) AS message_count,
               (SELECT MAX(created_at) FROM {messages_t} m WHERE m.inquiry_id = i.id) AS last_message_at
        FROM {inquiries_t} i
        WHERE LOWER(i.email) = LOWER(?)
           OR i.phone LIKE ?
           OR {_cast_id_sql("i.id")} = ?
        ORDER BY i.id DESC
    ''', (q, f"%{q}%", q))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def update_inquiry_status(inquiry_id, new_status):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'UPDATE {_tbl("inquiries")} SET status = ? WHERE id = ?', (new_status, inquiry_id))
    conn.commit()
    conn.close()


def delete_inquiry(inquiry_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'DELETE FROM {_tbl("inquiry_messages")} WHERE inquiry_id = ?', (inquiry_id,))
    cursor.execute(f'DELETE FROM {_tbl("inquiries")} WHERE id = ?', (inquiry_id,))
    conn.commit()
    conn.close()


def get_inquiry_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    inquiries_t = _tbl('inquiries')
    cursor.execute(f'SELECT COUNT(*) FROM {inquiries_t}')
    total = cursor.fetchone()[0]
    cursor.execute(f"SELECT COUNT(*) FROM {inquiries_t} WHERE status = 'New'")
    new_count = cursor.fetchone()[0]
    cursor.execute(f"SELECT COUNT(*) FROM {inquiries_t} WHERE status = 'Contacted'")
    contacted = cursor.fetchone()[0]
    cursor.execute(f"SELECT COUNT(*) FROM {inquiries_t} WHERE status = 'Converted'")
    converted = cursor.fetchone()[0]
    cursor.execute(f"SELECT COUNT(*) FROM {inquiries_t} WHERE status = 'Closed'")
    closed = cursor.fetchone()[0]
    cursor.execute(f'SELECT COUNT(*) FROM {_tbl("projects")}')
    projects_count = cursor.fetchone()[0]
    cursor.execute(f'SELECT COUNT(*) FROM {_tbl("inquiry_messages")}')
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
    params = (inquiry_id, sender, sender_name, recipient_email, subject, message, 1 if sent_via_email else 0, email_status)
    msg_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.inquiry_messages (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        '''
            INSERT INTO inquiry_messages (inquiry_id, sender, sender_name, recipient_email, subject, message, sent_via_email, email_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        params,
    )
    conn.commit()
    conn.close()
    return msg_id


def get_inquiry_messages(inquiry_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'''
        SELECT * FROM {_tbl("inquiry_messages")}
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
    projects_t = _tbl('projects')
    if category and category != 'All':
        cursor.execute(f'SELECT * FROM {projects_t} WHERE category = ? ORDER BY id DESC', (category,))
    else:
        cursor.execute(f'SELECT * FROM {projects_t} ORDER BY id DESC')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_featured_projects():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'SELECT * FROM {_tbl("projects")} WHERE featured = 1 ORDER BY id ASC')
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'SELECT * FROM {_tbl("projects")} WHERE id = ?', (project_id,))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def add_project(title, category, subtitle, description, client, tags, image_url, live_url, featured=1):
    conn = get_db_connection()
    cursor = conn.cursor()
    params = (title, category, subtitle, description, client, tags, image_url, live_url, 1 if featured else 0)
    project_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.projects (title, category, subtitle, description, client, tags, image_url, live_url, featured)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        '''
            INSERT INTO projects (title, category, subtitle, description, client, tags, image_url, live_url, featured)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''',
        params,
    )
    conn.commit()
    conn.close()
    return project_id


def update_project(project_id, title, category, subtitle, description, client, tags, image_url, live_url, featured):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'''
        UPDATE {_tbl("projects")}
        SET title = ?, category = ?, subtitle = ?, description = ?, client = ?, tags = ?, image_url = ?, live_url = ?, featured = ?
        WHERE id = ?
    ''', (title, category, subtitle, description, client, tags, image_url, live_url, 1 if featured else 0, project_id))
    conn.commit()
    conn.close()


def delete_project(project_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'DELETE FROM {_tbl("projects")} WHERE id = ?', (project_id,))
    conn.commit()
    conn.close()


# AI Assistant Sessions & Messages CRUD
def get_assistant_session_by_token(session_token):
    """Fetches an AI assistant session by its client session_token."""
    if not session_token:
        return None
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'SELECT * FROM {_tbl("assistant_sessions")} WHERE session_token = ?', (session_token.strip(),))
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
                f'UPDATE {_tbl("assistant_sessions")} SET page_context = ?, updated_at = {_now_sql()} WHERE id = ?',
                (page_context[:255], existing['id'])
            )
            conn.commit()
            conn.close()
            existing['page_context'] = page_context[:255]
        return existing

    conn = get_db_connection()
    cursor = conn.cursor()
    params = (session_token.strip(), (page_context or '/')[:255], '{}')
    session_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.assistant_sessions (session_token, page_context, state_json, message_count)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, 0)
        ''',
        '''
            INSERT INTO assistant_sessions (session_token, page_context, state_json, message_count)
            VALUES (?, ?, ?, 0)
        ''',
        params,
    )
    conn.commit()
    cursor.execute(f'SELECT * FROM {_tbl("assistant_sessions")} WHERE id = ?', (session_id,))
    row = _row_to_dict(cursor, cursor.fetchone())
    conn.close()
    return row


def update_assistant_session_state(session_id, state_json_str):
    """Persists conversation slot-filling state JSON for an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        f'UPDATE {_tbl("assistant_sessions")} SET state_json = ?, updated_at = {_now_sql()} WHERE id = ?',
        (state_json_str, session_id)
    )
    conn.commit()
    conn.close()


def link_assistant_session_inquiry(session_id, inquiry_id, visitor_name=None, visitor_phone=None, visitor_email=None):
    """Associates a captured inquiry lead and visitor contact details with an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(f'''
        UPDATE {_tbl("assistant_sessions")}
        SET inquiry_id = ?,
            visitor_name = COALESCE(?, visitor_name),
            visitor_phone = COALESCE(?, visitor_phone),
            visitor_email = COALESCE(?, visitor_email),
            updated_at = {_now_sql()}
        WHERE id = ?
    ''', (inquiry_id, visitor_name, visitor_phone, visitor_email, session_id))
    conn.commit()
    conn.close()


def add_assistant_message(session_id, role, content, intent=None, engine_mode='built-in', cards_json=None, quick_replies_json=None):
    """Appends a chat turn to assistant_messages and increments session message_count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    params = (session_id, role, content, intent, engine_mode, cards_json, quick_replies_json)
    msg_id = _insert_returning_id(
        cursor,
        '''
            INSERT INTO dbo.assistant_messages (session_id, role, content, intent, engine_mode, cards_json, quick_replies_json)
            OUTPUT INSERTED.id
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''',
        '''
            INSERT INTO assistant_messages (session_id, role, content, intent, engine_mode, cards_json, quick_replies_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''',
        params,
    )
    cursor.execute(
        f'UPDATE {_tbl("assistant_sessions")} SET message_count = message_count + 1, updated_at = {_now_sql()} WHERE id = ?',
        (session_id,)
    )
    conn.commit()
    conn.close()
    return msg_id


def get_assistant_messages(session_id, limit=100):
    """Returns chronological chat messages for an assistant session."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if get_db_backend() == 'mssql':
        cursor.execute('''
            SELECT TOP (?) * FROM dbo.assistant_messages
            WHERE session_id = ?
            ORDER BY id ASC
        ''', (limit, session_id))
    else:
        cursor.execute('''
            SELECT * FROM assistant_messages
            WHERE session_id = ?
            ORDER BY id ASC
            LIMIT ?
        ''', (session_id, limit))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_all_assistant_sessions(limit=50):
    """Returns recent assistant chat sessions for the Admin Console."""
    conn = get_db_connection()
    cursor = conn.cursor()
    if get_db_backend() == 'mssql':
        cursor.execute('''
            SELECT TOP (?) s.*,
                   (SELECT TOP 1 m.content FROM dbo.assistant_messages m WHERE m.session_id = s.id AND m.role = 'user' ORDER BY m.id DESC) AS last_user_message,
                   (SELECT TOP 1 m.intent FROM dbo.assistant_messages m WHERE m.session_id = s.id AND m.role = 'assistant' ORDER BY m.id DESC) AS last_intent
            FROM dbo.assistant_sessions s
            ORDER BY s.updated_at DESC, s.id DESC
        ''', (limit,))
    else:
        cursor.execute('''
            SELECT s.*,
                   (SELECT m.content FROM assistant_messages m WHERE m.session_id = s.id AND m.role = 'user' ORDER BY m.id DESC LIMIT 1) AS last_user_message,
                   (SELECT m.intent FROM assistant_messages m WHERE m.session_id = s.id AND m.role = 'assistant' ORDER BY m.id DESC LIMIT 1) AS last_intent
            FROM assistant_sessions s
            ORDER BY s.updated_at DESC, s.id DESC
            LIMIT ?
        ''', (limit,))
    rows = _rows_to_dicts(cursor, cursor.fetchall())
    conn.close()
    return rows


def get_assistant_stats():
    """Returns aggregate metrics for the AI Website Assistant."""
    conn = get_db_connection()
    cursor = conn.cursor()
    sessions_t = _tbl('assistant_sessions')
    messages_t = _tbl('assistant_messages')
    inquiries_t = _tbl('inquiries')
    cursor.execute(f'SELECT COUNT(*) FROM {sessions_t}')
    total_sessions = cursor.fetchone()[0]
    cursor.execute(f'SELECT COUNT(*) FROM {messages_t}')
    total_messages = cursor.fetchone()[0]
    cursor.execute(f'SELECT COUNT(*) FROM {sessions_t} WHERE inquiry_id IS NOT NULL')
    leads_captured = cursor.fetchone()[0]
    cursor.execute(f"SELECT COUNT(*) FROM {inquiries_t} WHERE source LIKE '%AI%'")
    ai_inquiries = cursor.fetchone()[0]
    conn.close()
    return {
        'sessions': total_sessions,
        'messages': total_messages,
        'leads_captured': leads_captured or ai_inquiries,
    }


if __name__ == '__main__':
    init_db()
    print(f"Database initialized successfully using backend: {get_db_backend()}")
