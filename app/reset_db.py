"""
Reset tool — clears all campaign data so a demo starts from an empty dashboard.

Run:  python -m app.reset_db

It empties the targets and events tables (keeping the schema) and leaves the
database file in place. The running server picks up the empty state on its
next request, so the live dashboard clears on its own within a few seconds.
"""
from app import config, db


def reset() -> None:
    """Ensures the tables exist, then removes every target and event."""
    db.init_db()
    db.clear_all()


if __name__ == "__main__":
    reset()
    summary = db.get_summary()
    print(f"Database reset: {config.DB_PATH}")
    print(f"targets={summary['total_targets']} "
          f"opened={summary['opened']} clicked={summary['clicked']}")
