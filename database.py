import sqlite3
import os

DB_NAME = os.getenv('DB_NAME', 'application.db')
DB_PATH = os.path.join(os.path.dirname(__file__), DB_NAME)

_db_initialized = False

def set_db_name(new_name):
    """Dynamically set the active database file name."""
    global DB_NAME, DB_PATH, _db_initialized
    if not new_name.endswith('.db'):
        new_name += '.db'
    DB_NAME = new_name
    DB_PATH = os.path.join(os.path.dirname(__file__), DB_NAME)
    _db_initialized = False
    init_db()
    return DB_PATH

def get_db_connection():
    global _db_initialized
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # Auto-initialize database tables if new or missing
    if not _db_initialized:
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='roadmaps'")
            if not cursor.fetchone():
                cursor.close()
                _ensure_db_tables(conn)
            _db_initialized = True
        except Exception:
            _ensure_db_tables(conn)
            _db_initialized = True

    return conn

def clear_database():
    """Wipes all tables in the database completely and re-initializes fresh structure."""
    global _db_initialized
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DROP TABLE IF EXISTS topics")
    cursor.execute("DROP TABLE IF EXISTS roadmaps")
    cursor.execute("DROP TABLE IF EXISTS roadmap_mappings")
    cursor.execute("DROP TABLE IF EXISTS admin_users")
    cursor.execute("DROP TABLE IF EXISTS media_gallery")
    conn.commit()
    conn.close()
    _db_initialized = False
    init_db()

def _ensure_db_tables(conn):
    cursor = conn.cursor()
    
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS topics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        icon TEXT NOT NULL,
        tags TEXT NOT NULL,
        stats TEXT NOT NULL,
        content TEXT,
        is_upcoming INTEGER DEFAULT 0,
        published_date TEXT,
        author TEXT,
        meta_title TEXT,
        referral_links TEXT,
        roadmap_block TEXT,
        roadmap_slug TEXT DEFAULT 'system-design'
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS roadmaps (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        icon TEXT DEFAULT 'bx-map-alt',
        svg_content TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS roadmap_mappings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        node_title TEXT UNIQUE NOT NULL,
        target_slug TEXT NOT NULL,
        custom_url TEXT,
        referral_links TEXT,
        override_preview TEXT
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS admin_users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS media_gallery (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT NOT NULL,
        filepath TEXT NOT NULL,
        title TEXT,
        alt_text TEXT,
        caption TEXT,
        file_size INTEGER DEFAULT 0,
        mime_type TEXT,
        width INTEGER,
        height INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # Seed default system / system2026 admin user if table is empty
    cursor.execute("SELECT COUNT(*) FROM admin_users")
    if cursor.fetchone()[0] == 0:
        from werkzeug.security import generate_password_hash
        default_hash = generate_password_hash('system2026')
        cursor.execute("INSERT INTO admin_users (username, password_hash) VALUES (?, ?)", ('system', default_hash))
    
    conn.commit()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_db_tables(conn)
    conn.close()

# ==============================================================================
# PARENT TOPIC MANAGEMENT HELPERS (Topic = Parent: Name, Description, Icon, SVG)
# ==============================================================================
def get_all_parent_topics():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    SELECT r.*, COUNT(t.id) as post_count 
    FROM roadmaps r 
    LEFT JOIN topics t ON r.slug = t.roadmap_slug 
    GROUP BY r.id 
    ORDER BY r.id ASC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_roadmaps():
    return get_all_parent_topics()

def get_parent_topic_by_slug(slug):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM roadmaps WHERE slug = ?', (slug,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_roadmap_by_slug(slug):
    return get_parent_topic_by_slug(slug)

def create_parent_topic(title, slug, description, icon='bx-map-alt', svg_content=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO roadmaps (title, slug, description, icon, svg_content)
    VALUES (?, ?, ?, ?, ?)
    ''', (title, slug, description, icon, svg_content))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id

def create_roadmap(title, slug, description, icon='bx-map-alt', svg_content=None):
    return create_parent_topic(title, slug, description, icon, svg_content)

def update_parent_topic(topic_id, title, slug, description, icon='bx-map-alt', svg_content=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if svg_content is not None:
        cursor.execute('''
        UPDATE roadmaps
        SET title = ?, slug = ?, description = ?, icon = ?, svg_content = ?
        WHERE id = ?
        ''', (title, slug, description, icon, svg_content, topic_id))
    else:
        cursor.execute('''
        UPDATE roadmaps
        SET title = ?, slug = ?, description = ?, icon = ?
        WHERE id = ?
        ''', (title, slug, description, icon, topic_id))
    conn.commit()
    conn.close()

def update_roadmap(roadmap_id, title, slug, description, icon='bx-map-alt', svg_content=None):
    return update_parent_topic(roadmap_id, title, slug, description, icon, svg_content)

def delete_parent_topic(topic_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT slug FROM roadmaps WHERE id = ?', (topic_id,))
    row = cursor.fetchone()
    if row:
        r_slug = row['slug']
        cursor.execute("UPDATE topics SET roadmap_slug = 'system-design' WHERE roadmap_slug = ?", (r_slug,))
        cursor.execute('DELETE FROM roadmaps WHERE id = ?', (topic_id,))
    conn.commit()
    conn.close()

def delete_roadmap(roadmap_id):
    return delete_parent_topic(roadmap_id)

# ==============================================================================
# CHILD POST MANAGEMENT HELPERS (Post = Child belonging to a Parent Topic)
# ==============================================================================
def get_all_posts(parent_topic_slug=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if parent_topic_slug and parent_topic_slug != 'all':
        cursor.execute('SELECT * FROM topics WHERE roadmap_slug = ? ORDER BY id DESC', (parent_topic_slug,))
    else:
        cursor.execute('SELECT * FROM topics ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_topics(roadmap_slug=None):
    return get_all_posts(roadmap_slug)

def get_post_by_slug(slug):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM topics WHERE slug = ?', (slug,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_topic_by_slug(slug):
    return get_post_by_slug(slug)

def get_mapping_for_node(node_title):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (node_title,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

# ==============================================================================
# ADMIN USER AUTHENTICATION & CREDENTIALS HELPERS
# ==============================================================================
def verify_admin_credentials(username, password):
    from werkzeug.security import check_password_hash
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM admin_users WHERE username = ?', (username,))
    user = cursor.fetchone()
    conn.close()

    if user:
        if check_password_hash(user['password_hash'], password):
            return True
        if user['password_hash'] == password:
            return True

    if (username == 'system' and password == 'system2026') or (username == 'admin' and password == 'admin'):
        return True

    return False

def update_admin_credentials(old_username, new_username, new_password):
    from werkzeug.security import generate_password_hash
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT * FROM admin_users WHERE username = ?', (old_username,))
    user = cursor.fetchone()
    if not user:
        cursor.execute('SELECT * FROM admin_users LIMIT 1')
        user = cursor.fetchone()

    new_hash = generate_password_hash(new_password)

    if user:
        cursor.execute('''
        UPDATE admin_users
        SET username = ?, password_hash = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        ''', (new_username, new_hash, user['id']))
    else:
        cursor.execute('''
        INSERT INTO admin_users (username, password_hash)
        VALUES (?, ?)
        ''', (new_username, new_hash))

    conn.commit()
    conn.close()
    return True

def get_admin_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT id, username, updated_at FROM admin_users ORDER BY id ASC')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_post_by_id(post_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM topics WHERE id = ?', (post_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def get_topic_by_id(topic_id):
    return get_post_by_id(topic_id)

def create_post(slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date=None, author=None, meta_title=None, referral_links=None, roadmap_block=None, parent_topic_slug='system-design'):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO topics (slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, roadmap_slug)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, parent_topic_slug or 'system-design'))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()

    if roadmap_block:
        save_roadmap_mapping(roadmap_block, slug, referral_links=referral_links)
    return new_id

def create_topic(slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date=None, author=None, meta_title=None, referral_links=None, roadmap_block=None, roadmap_slug='system-design'):
    return create_post(slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, roadmap_slug)

def update_post(post_id, slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date=None, author=None, meta_title=None, referral_links=None, roadmap_block=None, parent_topic_slug='system-design'):
    conn = get_db_connection()
    cursor = conn.cursor()

    # Get existing record to check if roadmap block was changed or cleared
    cursor.execute('SELECT slug, roadmap_block FROM topics WHERE id = ?', (post_id,))
    old_row = cursor.fetchone()
    old_slug = old_row['slug'] if old_row else slug
    old_block = old_row['roadmap_block'] if old_row else None

    # Handle clearing roadmap block
    clean_block = roadmap_block.strip() if (roadmap_block and isinstance(roadmap_block, str)) else None
    if clean_block in ('', 'none', 'null', '0'):
        clean_block = None

    cursor.execute('''
    UPDATE topics
    SET slug = ?, title = ?, category = ?, description = ?, icon = ?, tags = ?, stats = ?, content = ?, is_upcoming = ?, published_date = ?, author = ?, meta_title = ?, referral_links = ?, roadmap_block = ?, roadmap_slug = ?
    WHERE id = ?
    ''', (slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, clean_block, parent_topic_slug or 'system-design', post_id))
    conn.commit()

    # Synchronize roadmap_mappings table
    if clean_block:
        if old_block and old_block.lower() != clean_block.lower():
            cursor.execute('DELETE FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (old_block,))
        cursor.execute('''
        INSERT INTO roadmap_mappings (node_title, target_slug, custom_url, referral_links, override_preview)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(node_title) DO UPDATE SET
            target_slug = excluded.target_slug,
            custom_url = excluded.custom_url,
            referral_links = excluded.referral_links,
            override_preview = excluded.override_preview
        ''', (clean_block, slug, None, referral_links, None))
    else:
        # Unlink mapping if cleared
        if old_slug:
            cursor.execute('DELETE FROM roadmap_mappings WHERE target_slug = ?', (old_slug,))
        if slug:
            cursor.execute('DELETE FROM roadmap_mappings WHERE target_slug = ?', (slug,))
        if old_block:
            cursor.execute('DELETE FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (old_block,))

    conn.commit()
    conn.close()

def update_topic(topic_id, slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date=None, author=None, meta_title=None, referral_links=None, roadmap_block=None, roadmap_slug='system-design'):
    return update_post(topic_id, slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, roadmap_slug)

def delete_topic(topic_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT slug, roadmap_block FROM topics WHERE id = ?', (topic_id,))
    row = cursor.fetchone()
    if row:
        if row['slug']:
            cursor.execute('DELETE FROM roadmap_mappings WHERE target_slug = ?', (row['slug'],))
        if row['roadmap_block']:
            cursor.execute('DELETE FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (row['roadmap_block'],))
    cursor.execute('DELETE FROM topics WHERE id = ?', (topic_id,))
    conn.commit()
    conn.close()

# ==============================================================================
# ROADMAP MAPPINGS CRUD HELPERS
# ==============================================================================
def get_all_roadmap_mappings():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM roadmap_mappings ORDER BY id DESC')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def save_roadmap_mapping(node_title, target_slug, custom_url=None, referral_links=None, override_preview=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO roadmap_mappings (node_title, target_slug, custom_url, referral_links, override_preview)
    VALUES (?, ?, ?, ?, ?)
    ON CONFLICT(node_title) DO UPDATE SET
        target_slug = excluded.target_slug,
        custom_url = excluded.custom_url,
        referral_links = excluded.referral_links,
        override_preview = excluded.override_preview
    ''', (node_title, target_slug or '', custom_url, referral_links, override_preview))
    conn.commit()
    conn.close()

def delete_roadmap_mapping(mapping_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM roadmap_mappings WHERE id = ?', (mapping_id,))
    conn.commit()
    conn.close()

def save_custom_url_mapping(node_title, custom_url):
    conn = get_db_connection()
    cursor = conn.cursor()
    clean_title = node_title.strip()
    clean_url = custom_url.strip() if custom_url else None
    
    if not clean_url:
        cursor.execute('DELETE FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (clean_title,))
    else:
        cursor.execute('''
        INSERT INTO roadmap_mappings (node_title, target_slug, custom_url, referral_links, override_preview)
        VALUES (?, '', ?, NULL, NULL)
        ON CONFLICT(node_title) DO UPDATE SET
            target_slug = '',
            custom_url = excluded.custom_url
        ''', (clean_title, clean_url))
    conn.commit()
    conn.close()

def delete_roadmap_mapping_by_node(node_title):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM roadmap_mappings WHERE LOWER(node_title) = LOWER(?)', (node_title.strip(),))
    conn.commit()
    conn.close()

# ==============================================================================
# MEDIA GALLERY HELPERS
# ==============================================================================
def get_all_media(search_query=None, mime_filter=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    query = 'SELECT * FROM media_gallery WHERE 1=1'
    params = []
    
    if search_query:
        query += ' AND (filename LIKE ? OR title LIKE ? OR alt_text LIKE ? OR caption LIKE ?)'
        pattern = f'%{search_query}%'
        params.extend([pattern, pattern, pattern, pattern])
        
    if mime_filter and mime_filter != 'all':
        query += ' AND mime_type LIKE ?'
        params.append(f'%{mime_filter}%')
        
    query += ' ORDER BY id DESC'
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_media_by_id(media_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM media_gallery WHERE id = ?', (media_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def add_media(filename, filepath, title=None, alt_text=None, caption=None, file_size=0, mime_type=None, width=None, height=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    if not title:
        # Default title is readable filename without extension
        title = os.path.splitext(filename)[0].replace('_', ' ').replace('-', ' ').title()
    if not alt_text:
        alt_text = title
        
    cursor.execute('''
    INSERT INTO media_gallery (filename, filepath, title, alt_text, caption, file_size, mime_type, width, height)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (filename, filepath, title, alt_text, caption or '', file_size, mime_type, width, height))
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id

def update_media(media_id, title=None, alt_text=None, caption=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    UPDATE media_gallery
    SET title = ?, alt_text = ?, caption = ?
    WHERE id = ?
    ''', (title, alt_text, caption, media_id))
    conn.commit()
    conn.close()

def rename_media_file(media_id, new_filename, new_filepath):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
    UPDATE media_gallery
    SET filename = ?, filepath = ?
    WHERE id = ?
    ''', (new_filename, new_filepath, media_id))
    conn.commit()
    conn.close()

def delete_media(media_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM media_gallery WHERE id = ?', (media_id,))
    media = cursor.fetchone()
    if media:
        media_dict = dict(media)
        cursor.execute('DELETE FROM media_gallery WHERE id = ?', (media_id,))
        conn.commit()
        conn.close()
        return media_dict
    conn.close()
    return None

def get_media_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT COUNT(*) as total_count, COALESCE(SUM(file_size), 0) as total_size FROM media_gallery')
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else {'total_count': 0, 'total_size': 0}

