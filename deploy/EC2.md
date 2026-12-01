# Deploy to AWS EC2

This runs the same `docker compose` stack on one EC2 instance, with HTTPS in front.
LangSmith is used only for tracing; nothing is deployed to LangSmith.

## 1. Launch the instance

- **AMI:** Ubuntu 24.04 LTS (x86_64 or arm64 both work).
- **Size:** `t3.large` (2 vCPU, 8 GB) is enough for a few repos. Use `t3.xlarge` if you
  raise `PARALLEL_REPOS`.
- **Disk:** 40 GB gp3. Repos and wikis live on this disk (the `appdata` and `pgdata`
  volumes).
- **Security group:** allow 22 (SSH) from your IP only, and 80 + 443 from anywhere.
  Do **not** open 8000 or 5432.
- Optional: give it an **Elastic IP** and point a DNS name (e.g. `deps.example.com`) at it.

## 2. Install Docker

```bash
ssh ubuntu@<instance-ip>
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && newgrp docker
docker compose version
```

## 3. Copy the app and configure it

```bash
# from your PC (or git clone, if the code is in a repo)
scp -r MultiRepoInterdependency ubuntu@<instance-ip>:~/
ssh ubuntu@<instance-ip>
cd ~/MultiRepoInterdependency
cp .env.example .env
nano .env
```

Set at least:

```
SECRET_KEY=<output of: openssl rand -hex 32>
ADMIN_PASSWORD=<strong password>
ALLOW_SIGNUP=false
POSTGRES_PASSWORD=<strong password>
ANTHROPIC_API_KEY=<your key>
LANGSMITH_API_KEY=<your key, optional>
COOKIE_SECURE=true
APP_PORT=127.0.0.1:8000
```

`APP_PORT=127.0.0.1:8000` keeps the app reachable only from the instance itself; Caddy
(below) is the only thing facing the internet. Restrict `.env`: `chmod 600 .env`.

## 4. Start it

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f app worker
```

The containers restart on their own after a crash or a reboot (`restart: unless-stopped`).

## 5. HTTPS with Caddy

Caddy fetches and renews a Let's Encrypt certificate automatically. It needs the DNS name
from step 1.

```bash
sudo apt-get install -y caddy
sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
deps.example.com {
    reverse_proxy 127.0.0.1:8000
    request_body {
        max_size 500MB
    }
}
EOF
sudo systemctl reload caddy
```

Open `https://deps.example.com`. Without a DNS name, skip Caddy, set `APP_PORT=8000`,
`COOKIE_SECURE=false`, open port 8000 to your IP only, and use `http://<instance-ip>:8000`.

## 6. Keys

`.env` on the instance is the simplest option. For a stricter setup, keep the keys in
**AWS Secrets Manager** or **SSM Parameter Store** and write `.env` from them at boot,
using an instance role that can read only those secrets.

## 7. Backups

- **EBS snapshots:** in the EC2 console, add a Data Lifecycle Manager policy for daily
  snapshots of the instance volume. That covers both the database and the wikis.
- **Database dump:** add this nightly cron job:

```bash
docker compose -f ~/MultiRepoInterdependency/docker-compose.yml exec -T db \
  pg_dump -U mri mri | gzip > ~/backups/mri-$(date +%F).sql.gz
```

Copy the dumps to S3 with `aws s3 cp` if you want them off the instance.

- **Managed database later:** point `DATABASE_URL` in `.env` at an Amazon RDS Postgres
  instance and remove the `db` service. No code changes are needed.

## 8. Updating

```bash
cd ~/MultiRepoInterdependency
# copy the new code over (scp or git pull)
docker compose up -d --build
```

Data stays in the volumes. Never run `docker compose down -v` on the server: `-v` deletes them.

## 9. Scaling up later

- **More traces at once:** `docker compose up -d --scale worker=2`. Workers claim traces
  from Postgres with `SKIP LOCKED`, so two workers never take the same trace.
- **Bigger runs:** raise `PARALLEL_REPOS` and `OPENWIKI_PAGE_CONCURRENCY` within your
  provider's rate limits.
- **Images in ECR:** build once, push to ECR, and run the same compose file with
  `image:` pointing at ECR (or move to ECS) when you need more than one instance.
