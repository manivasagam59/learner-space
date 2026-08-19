from flask import Flask, render_template, jsonify, request, abort, session, redirect, url_for
from functools import wraps
from werkzeug.utils import secure_filename
import database
import os
import shutil
import mimetypes

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'system_design_archive_secret_key_2026')

# Ensure static/uploads folder exists
UPLOAD_FOLDER = os.path.join(app.static_folder, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def format_file_size(size_in_bytes):
    if not size_in_bytes:
        return '0 B'
    size = float(size_in_bytes)
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0 or unit == 'GB':
            return f"{size:.1f} {unit}" if unit != 'B' else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} GB"

# Session Authentication Protection Decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Ensure static/roadmap.svg exists
ASSET_SVG = os.path.join(os.path.dirname(__file__), 'assets', 'roadmap.svg')
STATIC_SVG = os.path.join(os.path.dirname(__file__), 'static', 'roadmap.svg')
if os.path.exists(ASSET_SVG) and not os.path.exists(STATIC_SVG):
    os.makedirs(os.path.dirname(STATIC_SVG), exist_ok=True)
    shutil.copyfile(ASSET_SVG, STATIC_SVG)

# Ensure database is initialized on startup
database.init_db()

@app.route('/')
def index():
    roadmaps = database.get_all_roadmaps()
    return render_template('index.html', roadmaps=roadmaps)

@app.route('/topics')
def topics():
    category = request.args.get('category', 'all')
    roadmap = request.args.get('roadmap', 'all')
    search_query = request.args.get('q', '').strip().lower()
    
    all_topics = database.get_all_topics(roadmap_slug=roadmap if roadmap != 'all' else None)
    roadmaps = database.get_all_roadmaps()
    
    # Process tags into list for Jinja rendering
    for t in all_topics:
        t['tags_list'] = [tag.strip() for tag in t['tags'].split(',')] if t['tags'] else []
        
    return render_template('topics.html', topics=all_topics, roadmaps=roadmaps, selected_category=category, selected_roadmap=roadmap, search_query=search_query)

@app.route('/topic/<slug>', endpoint='topic_detail')
@app.route('/topic_route/<slug>', endpoint='topic_route')
def topic_detail(slug):
    # 1. Check if slug matches a Parent Topic / Roadmap track
    active_roadmap = database.get_roadmap_by_slug(slug)
    if active_roadmap:
        roadmaps = database.get_all_roadmaps()
        child_posts = database.get_all_topics(roadmap_slug=active_roadmap['slug'])
        for p in child_posts:
            p['tags_list'] = [tag.strip() for tag in p['tags'].split(',')] if p['tags'] else []
        
        # Determine dynamic SVG graphic file path to load
        svg_filename = 'roadmap.svg'
        r_slug = active_roadmap['slug']
        custom_svg = os.path.join(app.static_folder, 'roadmaps', f'{r_slug}.svg')
        if os.path.exists(custom_svg):
            svg_filename = f'roadmaps/{r_slug}.svg'

        return render_template('topic_roadmap.html', roadmaps=roadmaps, active_roadmap=active_roadmap, child_posts=child_posts, svg_filename=svg_filename)
        
    # 2. Check if slug matches a Child Post article
    post = database.get_topic_by_slug(slug)
    if post:
        post['tags_list'] = [tag.strip() for tag in post['tags'].split(',')] if post['tags'] else []
        all_topics = database.get_all_topics()
        parent_roadmap = database.get_roadmap_by_slug(post.get('roadmap_slug', 'system-design'))
        return render_template('topic_detail.html', topic=post, all_topics=all_topics, parent_roadmap=parent_roadmap)
        
    abort(404)

@app.route('/api/topics')
def api_topics():
    all_topics = database.get_all_topics()
    for t in all_topics:
        t['tags'] = [tag.strip() for tag in t['tags'].split(',')] if t['tags'] else []
        t['url'] = f"/topic/{t['slug']}"
    return jsonify(all_topics)

# ==============================================================================
# AUTHENTICATION ROUTES
# ==============================================================================
@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('logged_in'):
        return redirect(url_for('admin_dashboard'))

    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()

        if database.verify_admin_credentials(username, password):
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('admin_dashboard'))
        else:
            error = 'Invalid authentication credentials. Please try again.'

    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/admin/change-credentials', methods=['POST'])
@login_required
def admin_change_credentials():
    old_username = session.get('username', 'system')
    new_username = request.form.get('username', '').strip()
    new_password = request.form.get('password', '').strip()

    if not new_username or not new_password:
        return jsonify({'success': False, 'error': 'Username and password cannot be empty.'})

    if len(new_password) < 4:
        return jsonify({'success': False, 'error': 'Password must be at least 4 characters long.'})

    database.update_admin_credentials(old_username, new_username, new_password)
    session['username'] = new_username
    return jsonify({'success': True, 'message': 'Admin credentials updated successfully!'})

# ==============================================================================
# ADMIN PORTAL ROUTES & CRUD ENDPOINTS
# ==============================================================================
@app.route('/admin')
@login_required
def admin_dashboard():
    roadmaps = database.get_all_roadmaps()
    selected_roadmap = request.args.get('roadmap', 'all')
    
    if selected_roadmap != 'all':
        topics = database.get_all_topics(selected_roadmap)
    else:
        topics = []

    all_posts = database.get_all_topics('all')
    for t in topics:
        t['tags_list'] = [tag.strip() for tag in t['tags'].split(',')] if t['tags'] else []

    stats = {
        'total_topics': len(roadmaps),
        'total_posts': len(all_posts),
        'published_posts': sum(1 for p in all_posts if p.get('content') and p.get('is_upcoming') == 0),
        'draft_posts': sum(1 for p in all_posts if not p.get('content') or p.get('is_upcoming') == 1)
    }
    return render_template('admin/dashboard.html', topics=topics, roadmaps=roadmaps, selected_roadmap=selected_roadmap, stats=stats, all_posts=all_posts)

@app.route('/admin/topic/new')
@login_required
def admin_new_topic():
    roadmaps = database.get_all_roadmaps()
    return render_template('admin/editor.html', topic=None, roadmaps=roadmaps)

@app.route('/admin/topic/edit/<int:topic_id>')
@login_required
def admin_edit_topic(topic_id):
    topic = database.get_topic_by_id(topic_id)
    if not topic:
        abort(404)
    roadmaps = database.get_all_roadmaps()
    return render_template('admin/editor.html', topic=topic, roadmaps=roadmaps)

@app.route('/admin/topic/save', methods=['POST'])
@login_required
def admin_save_topic():
    topic_id = request.form.get('id')
    slug = request.form.get('slug', '').strip().lower()
    title = request.form.get('title', '').strip()
    category = request.form.get('category', 'Foundations')
    description = request.form.get('description', '').strip()
    icon = request.form.get('icon', 'bx-book-open').strip()
    tags = request.form.get('tags', '').strip()
    stats = request.form.get('stats', 'Core Concept').strip()
    content = request.form.get('content', '').strip()
    is_upcoming = 1 if request.form.get('is_upcoming') == '1' else 0
    published_date = request.form.get('published_date', '').strip()
    author = request.form.get('author', '').strip()
    meta_title = request.form.get('meta_title', '').strip()
    referral_links = request.form.get('referral_links', '').strip()
    roadmap_block = request.form.get('roadmap_block', '').strip()
    roadmap_slug = request.form.get('roadmap_slug', 'system-design').strip()
    open_editor = request.form.get('open_editor', '0')

    # Handle SVG file upload or pasted SVG code for topic node graphic
    svg_code = request.form.get('svg_code', '').strip()
    svg_content = None
    if 'svg_file' in request.files:
        file = request.files['svg_file']
        if file and file.filename and file.filename.lower().endswith('.svg'):
            svg_content = file.read().decode('utf-8', errors='ignore').strip()
    if not svg_content and svg_code:
        svg_content = svg_code

    # Auto-generate slug if empty
    if not slug and title:
        import re
        slug = re.sub(r'[^a-z0-9\s-]', '', title.lower()).strip().replace(' ', '-')

    redirect_url = '/admin'
    if topic_id and topic_id.isdigit():
        existing = database.get_topic_by_id(int(topic_id))
        if existing:
            if 'roadmap_block' not in request.form and existing.get('roadmap_block'):
                roadmap_block = existing.get('roadmap_block')
            if 'roadmap_slug' not in request.form and existing.get('roadmap_slug'):
                roadmap_slug = existing.get('roadmap_slug')

        database.update_topic(int(topic_id), slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, roadmap_slug)
        if open_editor == '1':
            redirect_url = f'/admin/topic/edit/{topic_id}'
    else:
        new_id = database.create_topic(slug, title, category, description, icon, tags, stats, content, is_upcoming, published_date, author, meta_title, referral_links, roadmap_block, roadmap_slug)
        if open_editor == '1' and new_id:
            redirect_url = f'/admin/topic/edit/{new_id}'

    # Save SVG file if uploaded/pasted
    if svg_content and slug:
        roadmap_dir = os.path.join(app.static_folder, 'roadmaps')
        os.makedirs(roadmap_dir, exist_ok=True)
        svg_path = os.path.join(roadmap_dir, f'topic_{slug}.svg')
        with open(svg_path, 'w', encoding='utf-8') as f:
            f.write(svg_content)

    return jsonify({'success': True, 'redirect': redirect_url})

def transform_svg_to_theme(svg_text):
    if not svg_text or '<svg' not in svg_text:
        return svg_text

    import re

    # 1. Sanitize unescaped ampersands for valid XML parser compliance
    svg_text = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;)', '&amp;', svg_text)

    # 2. Replace font-family in inline style attributes (e.g. style="font-family: balsamiq...")
    svg_text = re.sub(
        r'(style="[^"]*font-family:\s*)[^";]+',
        r"\1'Inter', system-ui, sans-serif",
        svg_text
    )
    # Also catch standalone font-family CSS properties outside of style attributes
    svg_text = re.sub(
        r'(font-family:\s*)[^;<"]+',
        r"\1'Inter', system-ui, sans-serif",
        svg_text
    )

    # 3. Replace line stroke colors (blue / dark / purples) with theme cyan / purple glow
    svg_text = re.sub(r'stroke="#2b78e4"', 'stroke="#38bdf8"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'stroke="#2B78E4"', 'stroke="#38bdf8"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'stroke="#4136D4"', 'stroke="#c084fc"', svg_text, flags=re.IGNORECASE)

    # 4. Replace fill colors for topic nodes and containers
    svg_text = re.sub(r'fill="#fdff00"', 'fill="#1e293b"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'fill="#ffe599"', 'fill="#14161d"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'fill="#ffffff"', 'fill="#090a0f"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'fill="#fff"', 'fill="#090a0f"', svg_text, flags=re.IGNORECASE)

    # 5. Replace black strokes with theme border colors
    svg_text = re.sub(r'stroke="black"', 'stroke="#38bdf8"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'stroke="#000000"', 'stroke="#38bdf8"', svg_text, flags=re.IGNORECASE)
    svg_text = re.sub(r'stroke="#000"', 'stroke="#38bdf8"', svg_text, flags=re.IGNORECASE)

    # 6. Replace text/fill color — attribute form
    svg_text = re.sub(r'fill="(#000000|#000|black|#1[aA]1[aA]1[aA]|#111111|#111|#222222|#222|#333333|#333|#444444|#444)"', 'fill="#f8fafc"', svg_text, flags=re.IGNORECASE)

    # 6b. Replace text/fill/color in CSS style="" attributes (e.g. style="fill:#000; color:#333")
    # fill: <dark>
    svg_text = re.sub(
        r'(style="[^"]*\bfill\s*:\s*)(#000000|#000|black|#1[aA]1[aA]1[aA]|#111111|#111|#222222|#222|#333333|#333|#444444|#444)',
        r'\1#f8fafc',
        svg_text, flags=re.IGNORECASE
    )
    # color: <dark>
    svg_text = re.sub(
        r'(style="[^"]*\bcolor\s*:\s*)(#000000|#000|black|#1[aA]1[aA]1[aA]|#111111|#111|#222222|#222|#333333|#333|#444444|#444)',
        r'\1#f8fafc',
        svg_text, flags=re.IGNORECASE
    )
    # Standalone CSS property (inside <style> blocks) — fill: <dark>
    svg_text = re.sub(
        r'(\bfill\s*:\s*)(#000000|#000|black|#1[aA]1[aA]1[aA]|#111111|#111|#222222|#222|#333333|#333|#444444|#444)(?=[;\s}])',
        r'\1#f8fafc',
        svg_text, flags=re.IGNORECASE
    )

    # 7. Inject CDATA-protected CSS theme styles (font + hover effects)
    theme_style = """<style type="text/css"><![CDATA[
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
      svg, svg * { font-family: 'Inter', system-ui, sans-serif !important; }
      text, tspan { font-family: 'Inter', system-ui, sans-serif !important; font-weight: 600; fill: #f8fafc; }
      rect { rx: 6; ry: 6; }
      g[data-type="topic"]:hover rect, g[data-type="subtopic"]:hover rect {
        filter: drop-shadow(0 0 10px rgba(56,189,248,0.6));
        stroke: #38bdf8 !important;
      }
    ]]></style>"""

    # Inject style into <svg> root tag or replace existing
    if '<style' not in svg_text:
        svg_text = re.sub(r'(<svg[^>]*>)', r'\1' + theme_style, svg_text, count=1)
    else:
        # Replace existing style block content with our theme styles
        svg_text = re.sub(
            r'<style[^>]*>.*?</style>',
            theme_style,
            svg_text,
            count=1,
            flags=re.DOTALL
        )

    return svg_text

@app.route('/admin/roadmap/save', methods=['POST'])
@login_required
def admin_save_roadmap():
    roadmap_id = request.form.get('id')
    title = request.form.get('title', '').strip()
    slug = request.form.get('slug', '').strip().lower()
    description = request.form.get('description', '').strip()
    icon = request.form.get('icon', 'bx-map-alt').strip()
    svg_code = request.form.get('svg_code', '').strip()

    if not slug and title:
        import re
        slug = re.sub(r'[^a-z0-9\s-]', '', title.lower()).strip().replace(' ', '-')

    # Handle SVG file upload if present
    svg_content = None
    if 'svg_file' in request.files:
        file = request.files['svg_file']
        if file and file.filename and file.filename.lower().endswith('.svg'):
            svg_content = file.read().decode('utf-8', errors='ignore').strip()

    if not svg_content and svg_code:
        svg_content = svg_code

    if svg_content:
        svg_content = transform_svg_to_theme(svg_content)

    # Save to static/roadmaps/<slug>.svg file for static SVG object serving
    if svg_content and slug:
        roadmap_dir = os.path.join(app.static_folder, 'roadmaps')
        os.makedirs(roadmap_dir, exist_ok=True)
        svg_path = os.path.join(roadmap_dir, f'{slug}.svg')
        with open(svg_path, 'w', encoding='utf-8') as f:
            f.write(svg_content)

    if roadmap_id and roadmap_id.isdigit():
        database.update_roadmap(int(roadmap_id), title, slug, description, icon, svg_content)
    else:
        database.create_roadmap(title, slug, description, icon, svg_content)

    return jsonify({'success': True, 'redirect': '/admin'})

@app.route('/admin/roadmap/get_svg/<slug>')
@login_required
def admin_get_roadmap_svg(slug):
    roadmap = database.get_roadmap_by_slug(slug)
    svg_code = ""
    if roadmap and roadmap.get('svg_content'):
        svg_code = roadmap['svg_content']
    else:
        # Fallback to reading file static/roadmaps/<slug>.svg or static/roadmap.svg
        custom_svg = os.path.join(app.static_folder, 'roadmaps', f'{slug}.svg')
        fallback_svg = os.path.join(app.static_folder, 'roadmap.svg')
        target_path = custom_svg if os.path.exists(custom_svg) else (fallback_svg if os.path.exists(fallback_svg) else None)
        if target_path:
            with open(target_path, 'r', encoding='utf-8', errors='ignore') as f:
                svg_code = f.read()

    return jsonify({'success': True, 'slug': slug, 'svg_code': svg_code})

@app.route('/admin/roadmap/save_svg', methods=['POST'])
@login_required
def admin_save_roadmap_svg():
    slug = request.form.get('slug', '').strip().lower()
    svg_code = request.form.get('svg_code', '').strip()

    if not slug or not svg_code:
        return jsonify({'success': False, 'error': 'Missing slug or SVG content'}), 400

    # Auto convert SVG to dark theme
    transformed_svg = transform_svg_to_theme(svg_code)

    # Save to disk file
    roadmap_dir = os.path.join(app.static_folder, 'roadmaps')
    os.makedirs(roadmap_dir, exist_ok=True)
    svg_path = os.path.join(roadmap_dir, f'{slug}.svg')
    with open(svg_path, 'w', encoding='utf-8') as f:
        f.write(transformed_svg)

    # Update database svg_content
    roadmap = database.get_roadmap_by_slug(slug)
    if roadmap:
        database.update_roadmap(roadmap['id'], roadmap['title'], roadmap['slug'], roadmap['description'], roadmap['icon'], transformed_svg)

    return jsonify({'success': True, 'slug': slug, 'transformed_svg': transformed_svg})

@app.route('/admin/roadmap/delete/<int:roadmap_id>', methods=['POST'])
@login_required
def admin_delete_roadmap(roadmap_id):
    database.delete_roadmap(roadmap_id)
    return jsonify({'success': True, 'redirect': '/admin'})

@app.route('/api/roadmaps')
def api_roadmaps():
    roadmaps = database.get_all_roadmaps()
    return jsonify(roadmaps)

@app.route('/admin/post/map', methods=['POST'])
@login_required
def admin_map_post():
    post_id = request.form.get('post_id')
    roadmap_block = request.form.get('roadmap_block', '').strip()

    if not post_id or not post_id.isdigit():
        return jsonify({'success': False, 'error': 'Invalid post ID'}), 400

    post = database.get_post_by_id(int(post_id))
    if not post:
        return jsonify({'success': False, 'error': 'Post not found'}), 404

    database.update_post(
        post['id'], post['slug'], post['title'], post['category'],
        post['description'], post['icon'], post['tags'], post['stats'],
        post['content'], post['is_upcoming'], post['published_date'],
        post['author'], post['meta_title'], post['referral_links'],
        roadmap_block, post['roadmap_slug']
    )

    return jsonify({'success': True, 'post_id': post_id, 'roadmap_block': roadmap_block})

@app.route('/admin/roadmap/map_url', methods=['POST'])
@login_required
def admin_map_url():
    node_title = request.form.get('node_title', '').strip()
    custom_url = request.form.get('custom_url', '').strip()

    if not node_title:
        return jsonify({'success': False, 'error': 'Node title is required.'}), 400

    database.save_custom_url_mapping(node_title, custom_url)
    return jsonify({'success': True, 'node_title': node_title, 'custom_url': custom_url})

@app.route('/admin/roadmap/unmap_node', methods=['POST'])
@login_required
def admin_unmap_node():
    node_title = request.form.get('node_title', '').strip()
    if node_title:
        database.delete_roadmap_mapping_by_node(node_title)
    return jsonify({'success': True, 'node_title': node_title})

@app.route('/admin/topic/delete/<int:topic_id>', methods=['POST'])
@login_required
def admin_delete_topic(topic_id):
    database.delete_topic(topic_id)
    return jsonify({'success': True, 'redirect': '/admin'})

@app.route('/api/roadmap-mappings')
def api_roadmap_mappings():
    mappings = database.get_all_roadmap_mappings()
    return jsonify(mappings)

# ==============================================================================
# MEDIA GALLERY ROUTES & API ENDPOINTS
# ==============================================================================
@app.route('/admin/gallery')
@login_required
def admin_gallery():
    search_query = request.args.get('q', '').strip()
    mime_filter = request.args.get('filter', 'all').strip()
    roadmaps = database.get_all_roadmaps()
    media_list = database.get_all_media(search_query=search_query if search_query else None, mime_filter=mime_filter if mime_filter != 'all' else None)
    
    for item in media_list:
        item['formatted_size'] = format_file_size(item['file_size'])
        ext = os.path.splitext(item['filename'])[1].replace('.', '').upper()
        item['extension'] = ext if ext else 'FILE'

    stats_raw = database.get_media_stats()
    stats = {
        'total_count': stats_raw['total_count'],
        'total_size_formatted': format_file_size(stats_raw['total_size'])
    }

    return render_template('admin/gallery.html', media_list=media_list, roadmaps=roadmaps, stats=stats, search_query=search_query, selected_filter=mime_filter, active_tab='gallery')

@app.route('/admin/gallery/upload', methods=['POST'])
@login_required
def admin_gallery_upload():
    uploaded_files = request.files.getlist('files') or request.files.getlist('file')
    if not uploaded_files or (len(uploaded_files) == 1 and not uploaded_files[0].filename):
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
            return jsonify({'success': False, 'error': 'No file selected for upload.'}), 400
        return redirect(url_for('admin_gallery'))

    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif', 'svg', 'webp', 'avif', 'ico'}
    upload_dir = os.path.join(app.static_folder, 'uploads')
    os.makedirs(upload_dir, exist_ok=True)

    results = []
    for file in uploaded_files:
        if not file or not file.filename:
            continue
        
        orig_filename = secure_filename(file.filename)
        if not orig_filename:
            import time
            orig_filename = f"upload_{int(time.time())}.png"
            
        ext = os.path.splitext(orig_filename)[1].lower().replace('.', '')
        if ext not in allowed_extensions:
            continue

        filename = orig_filename
        target_path = os.path.join(upload_dir, filename)
        counter = 1
        name_part, ext_part = os.path.splitext(orig_filename)
        while os.path.exists(target_path):
            filename = f"{name_part}_{counter}{ext_part}"
            target_path = os.path.join(upload_dir, filename)
            counter += 1

        file.save(target_path)
        file_size = os.path.getsize(target_path)
        mime_type = mimetypes.guess_type(target_path)[0] or f"image/{ext}"

        width, height = None, None
        try:
            from PIL import Image
            with Image.open(target_path) as img:
                width, height = img.size
        except Exception:
            width, height = None, None

        relative_path = f"/static/uploads/{filename}"
        new_id = database.add_media(
            filename=filename,
            filepath=relative_path,
            title=name_part.replace('_', ' ').replace('-', ' ').title(),
            alt_text=name_part.replace('_', ' ').replace('-', ' ').title(),
            file_size=file_size,
            mime_type=mime_type,
            width=width,
            height=height
        )

        added_item = database.get_media_by_id(new_id)
        if added_item:
            added_item['formatted_size'] = format_file_size(added_item['file_size'])
            added_item['extension'] = ext.upper()
            results.append(added_item)

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json or request.form.get('json') == '1':
        return jsonify({'success': True, 'count': len(results), 'items': results})

    return redirect(url_for('admin_gallery'))

@app.route('/admin/gallery/update/<int:media_id>', methods=['POST'])
@login_required
def admin_gallery_update(media_id):
    title = request.form.get('title', '').strip()
    alt_text = request.form.get('alt_text', '').strip()
    caption = request.form.get('caption', '').strip()

    item = database.get_media_by_id(media_id)
    if not item:
        return jsonify({'success': False, 'error': 'Media item not found.'}), 404

    database.update_media(media_id, title=title, alt_text=alt_text, caption=caption)
    updated_item = database.get_media_by_id(media_id)
    if updated_item:
        updated_item['formatted_size'] = format_file_size(updated_item['file_size'])
        ext = os.path.splitext(updated_item['filename'])[1].replace('.', '').upper()
        updated_item['extension'] = ext if ext else 'FILE'
    return jsonify({'success': True, 'item': updated_item})

@app.route('/admin/gallery/rename/<int:media_id>', methods=['POST'])
@login_required
def admin_gallery_rename(media_id):
    new_name = request.form.get('new_filename', '').strip()
    if not new_name:
        return jsonify({'success': False, 'error': 'Filename cannot be empty.'}), 400

    item = database.get_media_by_id(media_id)
    if not item:
        return jsonify({'success': False, 'error': 'Media item not found.'}), 404

    old_filename = item['filename']
    old_ext = os.path.splitext(old_filename)[1].lower()

    # Ensure new_name retains extension or add old extension if missing
    new_ext = os.path.splitext(new_name)[1].lower()
    if not new_ext:
        new_name = new_name + old_ext

    clean_filename = secure_filename(new_name)
    if not clean_filename:
        return jsonify({'success': False, 'error': 'Invalid filename format.'}), 400

    upload_dir = os.path.join(app.static_folder, 'uploads')
    old_file_path = os.path.join(upload_dir, old_filename)
    new_file_path = os.path.join(upload_dir, clean_filename)

    if clean_filename != old_filename:
        if os.path.exists(new_file_path):
            return jsonify({'success': False, 'error': f'A file named "{clean_filename}" already exists.'}), 400

        if os.path.exists(old_file_path):
            try:
                os.rename(old_file_path, new_file_path)
            except Exception as e:
                return jsonify({'success': False, 'error': f'Failed to rename file on disk: {str(e)}'}), 500

        relative_path = f"/static/uploads/{clean_filename}"
        database.rename_media_file(media_id, clean_filename, relative_path)

    updated_item = database.get_media_by_id(media_id)
    if updated_item:
        updated_item['formatted_size'] = format_file_size(updated_item['file_size'])
        ext = os.path.splitext(updated_item['filename'])[1].replace('.', '').upper()
        updated_item['extension'] = ext if ext else 'FILE'

    return jsonify({'success': True, 'item': updated_item})

@app.route('/admin/gallery/convert-webp/<int:media_id>', methods=['POST'])
@login_required
def admin_gallery_convert_webp(media_id):
    item = database.get_media_by_id(media_id)
    if not item:
        return jsonify({'success': False, 'error': 'Media item not found.'}), 404

    filename = item['filename']
    upload_dir = os.path.join(app.static_folder, 'uploads')
    source_path = os.path.join(upload_dir, filename)

    if not os.path.exists(source_path):
        return jsonify({'success': False, 'error': 'Source image file not found on disk.'}), 404

    name_part, ext_part = os.path.splitext(filename)
    if ext_part.lower() == '.webp':
        return jsonify({'success': False, 'error': 'This image is already in WebP format.'}), 400

    try:
        from PIL import Image
        with Image.open(source_path) as img:
            if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
                conv_img = img.convert('RGBA')
            elif img.mode != 'RGB':
                conv_img = img.convert('RGB')
            else:
                conv_img = img

            new_filename = f"{name_part}.webp"
            target_path = os.path.join(upload_dir, new_filename)
            counter = 1
            while os.path.exists(target_path):
                new_filename = f"{name_part}_{counter}.webp"
                target_path = os.path.join(upload_dir, new_filename)
                counter += 1

            conv_img.save(target_path, 'WEBP', quality=82, optimize=True)
            width, height = conv_img.size

        new_file_size = os.path.getsize(target_path)
        old_file_size = item['file_size'] or os.path.getsize(source_path)
        savings_pct = round(((old_file_size - new_file_size) / old_file_size) * 100) if old_file_size > 0 and old_file_size > new_file_size else 0

        relative_path = f"/static/uploads/{new_filename}"
        new_title = f"{item.get('title') or name_part} (WebP)"
        new_id = database.add_media(
            filename=new_filename,
            filepath=relative_path,
            title=new_title,
            alt_text=item.get('alt_text') or new_title,
            caption=item.get('caption'),
            file_size=new_file_size,
            mime_type='image/webp',
            width=width,
            height=height
        )

        added_item = database.get_media_by_id(new_id)
        if added_item:
            added_item['formatted_size'] = format_file_size(added_item['file_size'])
            added_item['extension'] = 'WEBP'

        old_size_str = format_file_size(old_file_size)
        new_size_str = format_file_size(new_file_size)

        return jsonify({
            'success': True,
            'item': added_item,
            'savings_pct': savings_pct,
            'old_size': old_size_str,
            'new_size': new_size_str,
            'message': f"Converted to WebP! Reduced from {old_size_str} to {new_size_str} ({savings_pct}% smaller)."
        })

    except ImportError:
        return jsonify({'success': False, 'error': 'PIL/Pillow library is required for image conversion. Please install Pillow in your Python environment.'}), 500
    except Exception as e:
        return jsonify({'success': False, 'error': f'Failed to convert image: {str(e)}'}), 500

@app.route('/admin/gallery/delete/<int:media_id>', methods=['POST'])
@login_required
def admin_gallery_delete(media_id):
    deleted_media = database.delete_media(media_id)
    if deleted_media:
        filename = deleted_media.get('filename')
        if filename:
            file_path = os.path.join(app.static_folder, 'uploads', filename)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception:
                    pass
        return jsonify({'success': True, 'media_id': media_id})
    return jsonify({'success': False, 'error': 'Media file not found.'}), 404

@app.route('/api/gallery')
def api_gallery():
    search_query = request.args.get('q', '').strip()
    mime_filter = request.args.get('filter', 'all').strip()
    items = database.get_all_media(search_query=search_query if search_query else None, mime_filter=mime_filter if mime_filter != 'all' else None)
    for item in items:
        item['formatted_size'] = format_file_size(item['file_size'])
        ext = os.path.splitext(item['filename'])[1].replace('.', '').upper()
        item['extension'] = ext if ext else 'FILE'
    return jsonify({'success': True, 'items': items})

@app.errorhandler(404)
def page_not_found(e):
    return render_template('base.html', content="<div class='container' style='padding: 5rem 0; text-align: center;'><h1>404 - Page Not Found</h1><p>The requested topic or page does not exist.</p><a href='/topics' class='btn' style='color: var(--accent-white); font-weight: 600;'>← Return to Topic Catalog</a></div>"), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
