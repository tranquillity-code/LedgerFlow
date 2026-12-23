"""Preserve edits and soft deletion on deduplicated bills."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

TABLE = "deduplicated_transactions"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column(TABLE, sa.Column("edited_fields", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column(TABLE, sa.Column("updated_at", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table(TABLE) as batch:
        batch.drop_column("updated_at")
        batch.drop_column("edited_fields")
        batch.drop_column("is_deleted")
