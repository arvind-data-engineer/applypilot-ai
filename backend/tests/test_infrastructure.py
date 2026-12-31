"""Static infrastructure checks for Docker Compose and environment files."""

from __future__ import annotations

from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_docker_compose_defines_postgres_and_redis() -> None:
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))

    services = compose["services"]
    assert set(services.keys()) == {"postgres", "redis"}
    assert services["postgres"]["image"].startswith("postgres:")
    assert services["redis"]["image"].startswith("redis:")


def test_docker_compose_has_healthchecks_volumes_and_restart_policies() -> None:
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]

    for name in ("postgres", "redis"):
        assert "healthcheck" in services[name]
        assert "test" in services[name]["healthcheck"]
        assert services[name].get("restart") in {"unless-stopped", "always", "on-failure"}

    assert "postgres_data" in compose["volumes"]
    assert "redis_data" in compose["volumes"]
    assert compose["volumes"]["postgres_data"]["name"] == "applypilot_postgres_data"


def test_docker_compose_binds_ports_to_localhost_only() -> None:
    compose = yaml.safe_load((PROJECT_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))

    for service in compose["services"].values():
        for port in service.get("ports", []):
            assert str(port).startswith("127.0.0.1:"), f"Port must bind to localhost: {port}"
            assert ":" in str(port)


def test_env_example_has_no_real_secret_values() -> None:
    content = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert "GROQ_API_KEY=" in content
    assert "OPENAI_API_KEY=" in content
    assert "DATABASE_URL=" in content
    assert "REDIS_URL=" in content
    # Placeholder values must be clearly local development placeholders.
    for line in content.splitlines():
        if line.startswith(("GROQ_API_KEY=", "OPENAI_API_KEY=")):
            value = line.split("=", 1)[1].strip()
            assert value == ""


def test_gitignore_excludes_env_files_but_keeps_example() -> None:
    content = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    lines = {line.strip().rstrip("/") for line in content.splitlines()}
    assert ".env" in lines
    assert "!.env.example" in lines
    assert "backend/.venv" in lines
    assert "frontend/node_modules" in lines


def test_alembic_baseline_migration_exists() -> None:
    versions = PROJECT_ROOT / "backend" / "migrations" / "versions"
    files = list(versions.glob("*.py"))
    assert len(files) >= 1
    assert any("baseline" in path.name for path in files)
