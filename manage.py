import argparse
import sys
import database

def main():
    parser = argparse.ArgumentParser(description="Learner Space - Admin CLI Management Tool")
    subparsers = parser.add_subparsers(dest="command", help="Available Commands")

    # Command 1: change-credentials
    pwd_parser = subparsers.add_parser("change-credentials", help="Change admin username and password")
    pwd_parser.add_argument("-u", "--username", help="New admin username")
    pwd_parser.add_argument("-p", "--password", help="New admin password")
    pwd_parser.add_argument("-o", "--old-username", default="system", help="Current admin username to replace")

    # Command 2: reset-admin
    reset_parser = subparsers.add_parser("reset-admin", help="Reset admin credentials to default (system / system2026)")

    # Command 3: list-users
    subparsers.add_parser("list-users", help="List all registered admin users")

    # Command 4: init-db
    subparsers.add_parser("init-db", help="Initialize or migrate SQLite database tables")

    # Command 5: clear-db
    clear_parser = subparsers.add_parser("clear-db", help="Wipe all tables and reset SQLite database completely")
    clear_parser.add_argument("-f", "--force", action="store_true", help="Force wipe without confirmation prompt")

    # Command 6: set-dbname
    dbname_parser = subparsers.add_parser("set-dbname", help="Change active SQLite database file name")
    dbname_parser.add_argument("-n", "--name", required=True, help="New database file name (e.g. app_custom.db)")

    args = parser.parse_args()

    # Ensure DB is initialized
    database.init_db()

    if args.command == "change-credentials":
        new_user = args.username
        new_pass = args.password
        old_user = args.old_username

        if not new_user:
            new_user = input("Enter new admin username: ").strip()
        if not new_pass:
            import getpass
            new_pass = getpass.getpass("Enter new admin password: ").strip()

        if not new_user or not new_pass:
            print("[ERROR] Username and password cannot be empty.")
            sys.exit(1)

        database.update_admin_credentials(old_user, new_user, new_pass)
        print(f"\n[SUCCESS] Admin credentials updated successfully!")
        print(f" -> Username: {new_user}")
        print(f" -> Password updated securely.\n")

    elif args.command == "reset-admin":
        database.update_admin_credentials('system', 'system', 'system2026')
        print("\n[SUCCESS] Admin credentials reset to default:")
        print(" -> Username: system")
        print(" -> Password: system2026\n")

    elif args.command == "list-users":
        users = database.get_admin_users()
        print("\n--- Registered Admin Users ---")
        for u in users:
            print(f"ID: #{u['id']} | Username: {u['username']} | Last Updated: {u['updated_at']}")
        print("------------------------------\n")

    elif args.command == "init-db":
        print("\n[SUCCESS] Database tables verified and initialized.\n")

    elif args.command == "clear-db":
        if not args.force:
            confirm = input("WARNING: This will permanently wipe all tables and data! Type 'YES' to confirm: ").strip()
            if confirm != "YES":
                print("[CANCELLED] Database wipe cancelled.")
                sys.exit(0)
        database.clear_database()
        print("\n[SUCCESS] Database completely cleared and re-initialized with fresh seed tables.\n")

    elif args.command == "set-dbname":
        new_path = database.set_db_name(args.name)
        print(f"\n[SUCCESS] Active database name set to: {database.DB_NAME}")
        print(f" -> Absolute Path: {new_path}")
        print(" -> Initializing database structure...")
        database.init_db()
        print(" -> Ready!\n")

    else:
        parser.print_help()

if __name__ == "__main__":
    main()
