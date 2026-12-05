#!/usr/bin/env python3
"""
Management CLI for AI Picture Book application.
"""

import os
import sys
import click
from pathlib import Path

# Add the src directory to Python path
src_dir = Path(__file__).parent
sys.path.insert(0, str(src_dir))

@click.group()
def cli():
    """AI Picture Book management CLI."""
    pass

@cli.command()
@click.password_option('--password', confirmation_prompt=True)
def init_db(password):
    """Initialize an empty database and create the first administrator."""
    from server import app
    from server.models import initialize
    from alembic.config import Config
    from alembic import command

    try:
        with app.app_context():
            if initialize(password):
                cfg = Config(src_dir / 'alembic.ini')
                cfg.set_main_option('script_location', str(src_dir / 'migrations'))
                cfg.set_main_option('sqlalchemy.url', app.config['SQLALCHEMY_DATABASE_URI'].replace('%', '%%'))
                command.stamp(cfg, 'head')
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo("Empty database initialized and stamped at the current schema.")

@cli.command()
def create_tables():
    """Create database tables."""
    from server import app, db
    
    with app.app_context():
        click.echo("Creating database tables...")
        db.create_all()
        click.echo("Database tables created successfully!")

@cli.command()
@click.option('--user-count', type=click.IntRange(1, 100), default=1)
def create_users(user_count):
    """Create additional accounts and show their unique passwords once."""
    from server.models import create_event
    for user_id, password in create_event(user_count):
        click.echo(f"{user_id} {password}")

@cli.command("migrate-chat-model")
@click.option("--from-model", "source_models", multiple=True, required=True)
@click.option("--to-model", "target_model", required=True)
def migrate_chat_model(source_models, target_model):
    """Migrate a known legacy chat model without changing other data."""
    from server import app
    from server.services.ai_router import router
    from server.services.runtime_settings import (
        migrate_llm_model,
        resolve_ai_runtime_settings,
    )

    with app.app_context():
        previous_model = resolve_ai_runtime_settings(router.cfg).get("llm_model")
        migrated = migrate_llm_model(router.cfg, source_models, target_model)
        if migrated:
            click.echo(f"Chat model migrated: {previous_model} -> {target_model}")
        else:
            click.echo(f"Chat model migration skipped: current={previous_model}")

@cli.command()
@click.argument('message')
def create_migration(message):
    """Create a new database migration."""
    import subprocess
    
    cmd = ['alembic', 'revision', '--autogenerate', '-m', message]
    result = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True)
    
    if result.returncode == 0:
        click.echo(f"Migration created: {message}")
        click.echo(result.stdout)
    else:
        click.echo(f"Error creating migration: {result.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.option('--revision', default='head', help='Revision to upgrade to')
def upgrade_db(revision):
    """Apply database migrations."""
    import subprocess
    
    cmd = ['alembic', 'upgrade', revision]
    result = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True)
    
    if result.returncode == 0:
        click.echo(f"Database upgraded to: {revision}")
        click.echo(result.stdout)
    else:
        click.echo(f"Error upgrading database: {result.stderr}", err=True)
        sys.exit(1)

@cli.command()
@click.option('--revision', default='-1', help='Revision to downgrade to')
def downgrade_db(revision):
    """Rollback database migrations."""
    import subprocess
    
    cmd = ['alembic', 'downgrade', revision]
    result = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True)
    
    if result.returncode == 0:
        click.echo(f"Database downgraded to: {revision}")
        click.echo(result.stdout)
    else:
        click.echo(f"Error downgrading database: {result.stderr}", err=True)
        sys.exit(1)

@cli.command()
def current_revision():
    """Show current database revision."""
    import subprocess
    
    cmd = ['alembic', 'current']
    result = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True)
    
    if result.returncode == 0:
        click.echo("Current database revision:")
        click.echo(result.stdout)
    else:
        click.echo(f"Error getting current revision: {result.stderr}", err=True)

@cli.command()
def show_history():
    """Show migration history."""
    import subprocess
    
    cmd = ['alembic', 'history']
    result = subprocess.run(cmd, cwd=src_dir, capture_output=True, text=True)
    
    if result.returncode == 0:
        click.echo("Migration history:")
        click.echo(result.stdout)
    else:
        click.echo(f"Error getting migration history: {result.stderr}", err=True)

if __name__ == '__main__':
    cli()
