# Stacks

Every application service runs in Docker from its own directory under `/srv/stacks` on the node.

```
/srv/stacks/<service>/
├── compose.yaml
├── .env              not in git; .env.example next to it
├── data/             persistent data, included in the backup
└── backup-hook       optional executable, run before each backup (database dumps into data/)
```

Rules:

- Image published for `linux/arm64`: check with `docker manifest inspect <image> | grep arm64`.
- Ports bound to `127.0.0.1` only (`"127.0.0.1:<port>:<port>"`). Public access goes through the Cloudflare Tunnel.
- `restart: unless-stopped`.
- A version tag (full or major), never `latest`.
- Listed in `/etc/charmlab/services.toml` so `charmlab-status` checks it.
