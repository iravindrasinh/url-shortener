"""Add expiry and activation state to short links."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("urls", sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "urls",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )


def downgrade():
    op.drop_column("urls", "is_active")
    op.drop_column("urls", "expires_at")
