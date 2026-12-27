"""Add accounts, link ownership, and daily click totals."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("email", sa.String(length=254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
    )
    op.add_column("urls", sa.Column("user_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_urls_user_id_users", "urls", "users", ["user_id"], ["id"])
    op.create_index("ix_urls_user_id", "urls", ["user_id"])
    # Historical links have no known owner. Keep those rows intact and let
    # each new account create the same destination independently.
    op.drop_constraint("urls_original_url_key", "urls", type_="unique")
    op.create_unique_constraint("uq_urls_user_original", "urls", ["user_id", "original_url"])
    op.create_table(
        "clicks",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("url_id", sa.Integer(), sa.ForeignKey("urls.id", ondelete="CASCADE"), nullable=False),
        sa.Column("click_date", sa.Date(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.UniqueConstraint("url_id", "click_date", name="uq_clicks_url_date"),
    )


def downgrade():
    op.drop_table("clicks")
    op.drop_constraint("uq_urls_user_original", "urls", type_="unique")
    op.drop_index("ix_urls_user_id", table_name="urls")
    op.drop_constraint("fk_urls_user_id_users", "urls", type_="foreignkey")
    op.drop_column("urls", "user_id")
    op.create_unique_constraint("urls_original_url_key", "urls", ["original_url"])
    op.drop_table("users")
