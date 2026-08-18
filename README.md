# System Design & Developer Learning Roadmaps Platform

A modern, high-performance web platform for interactive software engineering roadmaps, architecture blueprints, distributed system guides, and technical implementation articles. Built with **Flask**, **SQLite**, and a sleek **Dark Theme UI System**.

---

## Key Features

### 1. Interactive Visual Roadmaps
* **Dynamic SVG Graphic Renderers**: End-to-end architecture diagrams (System Design, Backend, Frontend, Distributed Systems).
* **Interactive SVG Node Click-to-Explore**: Click any block/node on the graphic to reveal detailed article previews inside a slide-over drawer.
* **Draggable Width Resizer**: Adjust the right-side detail drawer width dynamically up to 75% of screen width.

### 2. Interactive Learning Mastery Progress Tracker
* **Real-time Completion Progress**: Dynamic progress bar calculating completion percentage across roadmap nodes.
* **3-State Node Statuses**: Mark roadmap nodes as `To Learn`, `In Progress` (`#fbbf24`), or `Learned` (`#4ade80`).
* **Visual SVG Node Badging**: Nodes marked as *Learned* or *In Progress* illuminate on the interactive SVG diagram with glowing borders.
* **Local Persistence**: Learning progress persists automatically in `localStorage`.

### 3. Real-Time Fuzzy Global Search with Auto-Suggestions
* **Multi-Attribute Search Scoring**: Searches across titles, categories, tags, descriptions, and mapped SVG roadmap blocks.
* **Floating Auto-Complete Overlay**: As you type, suggested matches appear with category badges and mapped node indicators.
* **Sleek Underline Keyword Highlighting**: Real-time keyword highlight on matching substrings.
* **Keyboard Navigation**: Press `/` or `Ctrl+K` to search, `↑`/`↓` to cycle options, `Enter` to open, `Esc` to dismiss.

### 4. Comprehensive Admin Control Center (`/admin`)
* **Topic Track & Post Management**: Organize parent topic tracks and child posts.
* **Visual Click-to-Map Modal**: Click directly on any node in an interactive SVG diagram preview to map posts to specific roadmap blocks.
* **Monaco Live Code & SVG Editor**: Built-in VS Code-style editor with real-time SVG preview.
* **Custom Glassmorphic Confirmation Modals**: Custom confirmation modals replacing default browser alerts.
* **Filtered Posts View**: Select specific topic tracks from the admin sidebar to view and manage assigned posts.

---

## Quick Start & Installation

### Prerequisites
* **Python 3.8+** installed on your system.

### 1. Installation
Clone or navigate to the project workspace directory and ensure dependencies are installed:

```bash
pip install flask werkzeug
```

### 2. Running the Application
Launch the Flask development server:

```bash
python app.py
```

Open your browser and navigate to:
* **Learner Space (Public Portal)**: [http://127.0.0.1:5000](http://127.0.0.1:5000)
* **Admin Control Center**: [http://127.0.0.1:5000/admin](http://127.0.0.1:5000/admin)

---

## Admin Portal Authentication

### Default Login Credentials
* **Username**: `system`
* **Password**: `system2026`

---

## Admin CLI Management Tool (`manage.py`)

The project includes a command-line interface (`manage.py`) for managing database state and updating admin credentials directly from your terminal.

### Usage Commands

#### 1. Change Admin Username & Password
```bash
# Update admin credentials via arguments
python manage.py change-credentials --username new_admin --password new_password

# Interactive mode (prompts securely for password)
python manage.py change-credentials
```

#### 2. Reset Admin Credentials to Default
Reset credentials back to default (`system` / `system2026`):
```bash
python manage.py reset-admin
```

#### 3. List Registered Admin Users
```bash
python manage.py list-users
```

#### 4. Clear & Reset Database
Wipe all tables and re-initialize a fresh database structure:
```bash
python manage.py clear-db --force
```

#### 5. Change Active Database Name
Change the active SQLite database file name dynamically:
```bash
python manage.py set-dbname --name app_custom.db
```

#### 6. Initialize / Migrate Database Tables
```bash
python manage.py init-db
```

---

## Database Architecture (`system_design.db`)

The SQLite database structure includes four primary tables:

| Table Name | Description |
| :--- | :--- |
| `roadmaps` | Stores parent topic tracks, icons, descriptions, and custom SVG diagram XML code. |
| `topics` | Stores content post articles, categories, Markdown content, tags, and roadmap node mappings. |
| `roadmap_mappings` | Binds SVG node titles to target article slugs or referral resources. |
| `admin_users` | Stores hashed admin credentials (`werkzeug.security`) and security timestamps. |

---

## Project Structure

```
sys/
├── app.py                   # Main Flask application routes & REST endpoints
├── database.py              # SQLite database initialization & CRUD helper methods
├── manage.py                # Command-line CLI admin management tool
├── system_design.db         # SQLite database file
├── README.md                # Project documentation
├── static/
│   ├── css/
│   │   └── style.css        # Core Dark Mode design system tokens & styles
│   ├── js/
│   │   ├── main.js          # Interactive SVG renderer, drawer engine & search
│   │   └── editor.js        # Admin Monaco SVG & Markdown live editor logic
│   └── *.svg                # Roadmap SVG diagram assets
└── templates/
    ├── base.html            # Core layout wrapper with Navbar & Footer
    ├── index.html           # Public Learner Space homepage & Topic Cards
    ├── topics.html          # Filterable Topics Grid & Search page
    ├── topic_roadmap.html   # Topic Roadmap viewer, Progress bar & Slide drawer
    ├── login.html           # Admin Portal authentication view
    └── admin/
        ├── dashboard.html   # Admin Control Center, Modals & Posts table
        └── editor.html      # Post content editor & preview pane
```

---

## License
Created for software engineering education, system design learning, and visual developer roadmap navigation.
"# learner-space" 
