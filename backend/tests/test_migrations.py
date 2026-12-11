from sqlalchemy import create_engine, inspect, text

from app.db.database import Base, _migrate


def test_old_database_is_topped_up_and_stamped(tmp_path):
    """A database made by the old create_all setup, missing a later column,
    is brought up to the baseline without losing its rows."""
    engine = create_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with engine.begin() as conn:
        Base.metadata.create_all(conn)
        conn.execute(text("ALTER TABLE feedback DROP COLUMN review_note"))
        conn.execute(text("INSERT INTO diseases (id, name) VALUES (0, 'Rice Blast')"))

    with engine.begin() as conn:
        _migrate(conn)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "0001"
        assert "review_note" in {c["name"] for c in inspect(conn).get_columns("feedback")}
        assert conn.execute(text("SELECT name FROM diseases")).scalar() == "Rice Blast"
