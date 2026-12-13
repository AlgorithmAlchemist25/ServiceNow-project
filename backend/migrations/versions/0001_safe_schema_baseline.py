"""Create the initial UniGuide schema snapshot without destructive operations."""

from alembic import op
import sqlalchemy as sa

revision = "0001_safe_schema_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    migration_context = op.get_context()
    if not migration_context.as_sql:
        from migrations.schema_guard import validate_baseline_shape

        validate_baseline_shape(op.get_bind(), require_all_tables=False)
    existing_tables = (
        set() if migration_context.as_sql
        else set(sa.inspect(op.get_bind()).get_table_names())
    )
    if 'concern_categories' not in existing_tables:
        op.create_table('concern_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(), nullable=False),
        sa.Column('label', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_concern_categories_code'), 'concern_categories', ['code'], unique=True)
        op.create_index(op.f('ix_concern_categories_id'), 'concern_categories', ['id'], unique=False)
        existing_tables.add('concern_categories')
    if 'departments' not in existing_tables:
        op.create_table('departments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('contact_details', sa.String(), nullable=True),
        sa.Column('office_hours', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('name')
        )
        op.create_index(op.f('ix_departments_id'), 'departments', ['id'], unique=False)
        existing_tables.add('departments')
    if 'users' not in existing_tables:
        op.create_table('users',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('full_name', sa.String(), nullable=False),
        sa.Column('university_identifier', sa.String(), nullable=True),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('password_hash', sa.String(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('university_identifier')
        )
        op.create_index(op.f('ix_users_email'), 'users', ['email'], unique=True)
        existing_tables.add('users')
    if 'routing_rules' not in existing_tables:
        op.create_table('routing_rules',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('priority_policy', sa.String(), nullable=False),
        sa.Column('escalation_config', sa.JSON(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['category_id'], ['concern_categories.id'], ),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_routing_rules_id'), 'routing_rules', ['id'], unique=False)
        existing_tables.add('routing_rules')
    if 'staff_profiles' not in existing_tables:
        op.create_table('staff_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.UUID(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=False),
        sa.Column('permissions', sa.JSON(), nullable=True),
        sa.Column('is_available', sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id')
        )
        op.create_index(op.f('ix_staff_profiles_id'), 'staff_profiles', ['id'], unique=False)
        existing_tables.add('staff_profiles')
    if 'tickets' not in existing_tables:
        op.create_table('tickets',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('ticket_number', sa.String(), nullable=False),
        sa.Column('student_id', sa.UUID(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('department_id', sa.Integer(), nullable=True),
        sa.Column('assigned_staff_id', sa.Integer(), nullable=True),
        sa.Column('parent_ticket_id', sa.UUID(), nullable=True),
        sa.Column('priority', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False),
        sa.Column('ai_confidence', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['assigned_staff_id'], ['staff_profiles.id'], ),
        sa.ForeignKeyConstraint(['category_id'], ['concern_categories.id'], ),
        sa.ForeignKeyConstraint(['department_id'], ['departments.id'], ),
        sa.ForeignKeyConstraint(['parent_ticket_id'], ['tickets.id'], ),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_tickets_ticket_number'), 'tickets', ['ticket_number'], unique=True)
        existing_tables.add('tickets')
    if 'attachments' not in existing_tables:
        op.create_table('attachments',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ticket_id', sa.UUID(), nullable=False),
        sa.Column('uploaded_by', sa.UUID(), nullable=False),
        sa.Column('storage_path', sa.String(), nullable=False),
        sa.Column('file_name', sa.String(), nullable=False),
        sa.Column('file_type', sa.String(), nullable=False),
        sa.Column('file_size', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_attachments_id'), 'attachments', ['id'], unique=False)
        existing_tables.add('attachments')
    if 'feedback' not in existing_tables:
        op.create_table('feedback',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ticket_id', sa.UUID(), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=True),
        sa.Column('feedback_text', sa.Text(), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.CheckConstraint('rating IS NULL OR (rating >= 1 AND rating <= 5)', name='check_feedback_rating'),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('ticket_id')
        )
        op.create_index(op.f('ix_feedback_id'), 'feedback', ['id'], unique=False)
        existing_tables.add('feedback')
    if 'ticket_history' not in existing_tables:
        op.create_table('ticket_history',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ticket_id', sa.UUID(), nullable=False),
        sa.Column('actor_user_id', sa.UUID(), nullable=True),
        sa.Column('previous_state', sa.String(), nullable=True),
        sa.Column('new_state', sa.String(), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('is_internal', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['actor_user_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_ticket_history_id'), 'ticket_history', ['id'], unique=False)
        existing_tables.add('ticket_history')
    if 'ticket_messages' not in existing_tables:
        op.create_table('ticket_messages',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('ticket_id', sa.UUID(), nullable=False),
        sa.Column('sender_id', sa.UUID(), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('is_internal', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.ForeignKeyConstraint(['sender_id'], ['users.id'], ),
        sa.ForeignKeyConstraint(['ticket_id'], ['tickets.id'], ),
        sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_ticket_messages_id'), 'ticket_messages', ['id'], unique=False)
        op.create_index(op.f('ix_ticket_messages_ticket_id'), 'ticket_messages', ['ticket_id'], unique=False)
        # ### end Alembic commands ###
        existing_tables.add('ticket_messages')

def downgrade() -> None:
    raise RuntimeError("The schema baseline is intentionally irreversible; review a backup manually.")
