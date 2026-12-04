"""Create the empty SmartHost database: python -m scripts.init_db."""
from app.database import database_path, initialize_database


def main():
    path = database_path()
    initialize_database(path)
    print(f"SQLite database initialized: {path.resolve()}")


if __name__ == "__main__":
    main()
