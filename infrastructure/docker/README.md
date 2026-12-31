# Docker infrastructure

The Phase 1 Docker Compose file is at the repository root:
`docker-compose.yml`.

It defines PostgreSQL 16 and Redis 7 with:

- Named persistent volumes
- Health checks
- Restart policies
- Localhost-only port binding
- A dedicated bridge network

This folder is reserved for additional Docker assets (for example database
init scripts or service-specific configuration) in later phases. Phase 1 needs
no extra files.
