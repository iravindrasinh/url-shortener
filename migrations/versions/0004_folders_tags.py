"""Add private folders and reusable tags."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "folders",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_folders_user_name"),
    )
    op.create_index("ix_folders_user_id", "folders", ["user_id"])
    op.create_table(
        "tags",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=40), nullable=False),
        sa.UniqueConstraint("user_id", "name", name="uq_tags_user_name"),
    )
    op.create_index("ix_tags_user_id", "tags", ["user_id"])
    op.add_column("urls", sa.Column("folder_id", sa.Integer(), nullable=True))
    op.create_foreign_key("fk_urls_folder_id_folders", "urls", "folders", ["folder_id"], ["id"], ondelete="SET NULL")
    op.create_index("ix_urls_folder_id", "urls", ["folder_id"])
    op.create_table(
        "url_tags",
        sa.Column("url_id", sa.Integer(), sa.ForeignKey("urls.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade():
    op.drop_table("url_tags")
    op.drop_index("ix_urls_folder_id", table_name="urls")
    op.drop_constraint("fk_urls_folder_id_folders", "urls", type_="foreignkey")
    op.drop_column("urls", "folder_id")
    op.drop_index("ix_tags_user_id", table_name="tags")
    op.drop_table("tags")
    op.drop_index("ix_folders_user_id", table_name="folders")
    op.drop_table("folders")
