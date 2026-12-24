"""Add accounts without assigning pre-existing bills to a public signup."""
from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

TABLES = ("transactions", "deduplicated_transactions")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String, unique=True, nullable=False),
        sa.Column("password_hash", sa.String, nullable=False),
        sqlite_autoincrement=True,
    )
    for table in TABLES:
        # SQLite 支持直接添加可空的外键列，保留历史 ID、索引及自增序列。
        op.execute(f"ALTER TABLE {table} ADD COLUMN user_id INTEGER REFERENCES users(id)")
        op.create_index(f"ix_{table}_user_id", table, ["user_id"])


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT COUNT(*) FROM users")):
        raise RuntimeError("已有用户，降级将丢失账号及账单归属，已停止")
    for table in reversed(TABLES):
        op.drop_index(f"ix_{table}_user_id", table_name=table)
        op.drop_column(table, "user_id")
    op.drop_table("users")
