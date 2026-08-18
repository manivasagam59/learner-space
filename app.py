from flask import Flask, render_template, jsonify, request, abort, session, redirect, url_for
from functools import wraps
import database
import os
import shutil

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'system_design_archive_secret_key_2026')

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
    return render_template('admin/dashboard.html', topics=topics, roadmaps=roadmaps, selected_roadmap=selected_roadmap, stats=stats)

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

    if roadmap_block:
        database.save_roadmap_mapping(roadmap_block, post['slug'], referral_links=post.get('referral_links'))

    return jsonify({'success': True, 'post_id': post_id, 'roadmap_block': roadmap_block})

@app.route('/admin/topic/delete/<int:topic_id>', methods=['POST'])
@login_required
def admin_delete_topic(topic_id):
    database.delete_topic(topic_id)
    return jsonify({'success': True, 'redirect': '/admin'})

@app.route('/api/roadmap-mappings')
def api_roadmap_mappings():
    mappings = database.get_all_roadmap_mappings()
    return jsonify(mappings)

@app.errorhandler(404)
def page_not_found(e):
    return render_template('base.html', content="<div class='container' style='padding: 5rem 0; text-align: center;'><h1>404 - Page Not Found</h1><p>The requested topic or page does not exist.</p><a href='/topics' class='btn' style='color: var(--accent-white); font-weight: 600;'>← Return to Topic Catalog</a></div>"), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)
