"""Create the PostgreSQL table for existing short links."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "urls",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("original_url", sa.String(), nullable=False, unique=True),
        sa.Column("short_code", sa.String(), nullable=False),
    )
    op.create_index("ix_urls_short_code", "urls", ["short_code"], unique=True)


def downgrade():
    op.drop_table("urls")
