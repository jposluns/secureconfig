# Changelog

Each secureconfig release, newest first, with the guides it added, changed or removed, or their number when there are many. A version listed with a guide is one its sources were read at. It does not show that the software was run or that any installation was updated. A guide listed with a newer version can hold other changes too, and can still cover the older one. A number of guides says nothing about the size of their changes. Each date is the date that the release states, in UTC. It can differ from the day of publication. This file starts at 1.1.0, which is compared with 1.0.1422.

## 1.1.13 (2027-01-02)

Act now if your certificate is from Google Trust Services (WE1-WE5), before 23 Feb 2027 if from any CA but Let's Encrypt, or if you used Certbot's --reuse-key: `free-certificates.md`. Act if you run nginx (`nginx.md`), HAProxy 3.5 (`haproxy.md`), Vault (`vault.md`) or Tailnet Lock (`tailscale.md`), or used our Airflow FAB setup (`workflow-orchestrators.md`) or MLflow password block (`mlflow.md`).

Guides whose sources were read at newer versions:

- `caddy.md`: Go 1.27.4 to 1.27.5
- `free-certificates.md`: acme.sh 3.1.7 to 3.1.8
- `go.md`: Go 1.27.4 to 1.27.5
- `haproxy.md`: HAProxy 3.5.0 to 3.5.2
- `nginx.md`: nginx 1.31.10 to 1.31.11
- `post-quantum.md`: Go 1.27.4 to 1.27.5; Traefik 3.8.0 to 3.8.3; nginx 1.31.10 to 1.31.11; HAProxy 3.5.0 to 3.5.2
- `traefik.md`: Go 1.27.4 to 1.27.5

Other changes in 17 guides: `apache.md`, `cloud-identity-proxies.md`, `cloudflare.md`, `docker.md`, `firebase-supabase.md`, `gitlab.md`, `host.md`, `machine-auth.md`, `mlflow.md`, `open-webui.md`, `python.md`, `self-signed.md`, `tailscale.md`, `time-series-metrics-stores.md`, `vault.md`, `wireguard.md`, `workflow-orchestrators.md`.

## 1.1.12 (2027-01-01)

Act if others could reach your OpenHands, LobeChat or AnythingLLM, even with a login: close it as `chat-uis.md` says. Do not remove it. Act if you run Budibase (`low-code-builders.md`), SGLang (`model-servers.md`) or OpenSSH before 8.2 (`host.md`), or used our Supabase view or profiles SQL, Firestore rule (`firebase-supabase.md`), Open WebUI setup (`open-webui.md`) or Laravel block (`php.md`).

Guides added, with versions their sources were read at:

- WordPress (`wordpress.md`): WordPress 7.2.0

Guides whose sources were read at newer versions:

- `admin-uis.md`: Grafana 13.2.2 to 13.4.0; Prometheus 3.14.0 to 3.17.0
- `bi-dashboards.md`: Metabase 0.65.3 to 0.66.1
- `chat-uis.md`: LobeHub 2.2.16 to 2.3.12
- `cloudflare.md`: cloudflared 2026.11.2 to 2026.12.2
- `code-server.md`: code-server 4.145.2 to 4.151.0
- `docker.md`: cloudflared container image 2026.9.3 to 2026.12.2
- `free-certificates.md`: Certbot and Certbot Cloudflare DNS plugin 5.10.0 to 5.12.1
- `frontend-frameworks.md`: SvelteKit adapter-node 5.5.7 to 6.0.8; Nuxt 4.0.0 to 4.7.1; Vite 8.3.1 to 8.4.6; Nitro 2.12.0 to 2.14.0
- `gitops-controllers.md`: Dex 2.45.1 to 2.46.1
- `gradio.md`: Gradio 6.31.0 to 6.34.0
- `headless-browser-services.md`: browserless 2.56.7 to 2.66.1
- `headless-cms-instant-api.md`: Directus 12.4.1 to 12.7.0
- `image-gen-uis.md`: ComfyUI 0.37.0 to 0.49.0
- `kubernetes.md`: Envoy Gateway 1.9.1 to 1.10.1
- `litellm.md`: LiteLLM 1.85.0 and 1.102.1 to 1.114.2
- `low-code-builders.md`: Baserow 2.3.4 to 3.0.2; Appsmith 2.7.2 to 2.8.4; Budibase 3.50.0 to 4.6.0; for its 3.x line, 3.46.0 to 3.51.0; Windmill 1.864.1 to 1.921.1
- `machine-auth.md`: Doppler CLI 3.76.6 to 3.77.1
- `mlflow.md`: MLflow 3.16.1 to 3.18.2
- `model-servers.md`: vLLM 0.30.0 to 0.36.0; SGLang 0.5.20 to 1.0.1
- `mongodb.md`: MongoDB 8.0.32 to 9.0.9
- `nats.md`: NATS Server 2.15.2 to 2.15.4; natscli 0.4.0 to 0.5.2
- `nextjs.md`: Next.js 16.3.6 to 16.5.3
- `nomad-consul.md`: Nomad 2.0.7 to 2.1.1; Consul 2.0.4 to 2.1.1
- `observability-components.md`: Loki 3.7.8 to 3.7.11
- `pocketbase.md`: Appwrite 2.7.0 to 2.8.1
- `post-quantum.md`: cloudflared 2026.11.2 to 2026.12.2
- `postgresql.md`: PostgreSQL 17.11 to 19.0
- `rabbitmq.md`: RabbitMQ 4.4.0 to 4.4.2
- `ray.md`: Ray 2.58.2 to 2.61.0
- `realtime-voice-infra.md`: LiveKit 1.13.7 to 1.14.1
- `search-engines.md`: Meilisearch 1.53.3 to 1.60.2
- `self-hosted-error-trackers.md`: Sentry 26.10.1 to 26.12.1
- `server-admin-panels.md`: Cockpit 368 to 375
- `streamlit.md`: Streamlit 1.64.0 to 1.68.0
- `time-series-metrics-stores.md`: VictoriaMetrics single-node 1.155.0 to 1.158.0; VictoriaMetrics cluster 1.155.0-cluster to 1.158.0-cluster
- `traefik.md`: Traefik 3.8.0 to 3.8.3
- `tunnels.md`: frp 0.72.0 to 0.72.1
- `workflow-orchestrators.md`: Apache Airflow 3.3.2 to 3.4.1; Prefect 3.1.8 to 3.9.8; Apache Airflow FAB provider 3.9.0 to 3.12.0

Other changes in 69 guides.

## 1.1.11 (2026-12-31)

Act if you took the LobeChat steps of release 1.1.10 (`chat-uis.md`): look again that no LobeChat without a login runs, because a timer, a cron job or a user service can start one again. Act too if you changed a Supabase view as release 1.1.10 or earlier said (`firebase-supabase.md`): a grant that you gave for it can open the table itself.

Changes in 3 guides: `bi-dashboards.md`, `chat-uis.md`, `firebase-supabase.md`.

## 1.1.10 (2026-12-30)

Act now if you started LobeChat with the block of `chat-uis.md` in release 1.1.9 or earlier: it runs without a login. Take the four steps at the start of the LobeChat section in the newest version of that guide, in their order. In the first one you pause the app and revoke each provider key that you gave it.

Changes in 3 guides: `chat-uis.md`, `exposure-index.md`, `model-servers.md`.

## 1.1.9 (2026-12-30)

Act if you followed `host.md` of release 1.1.8 or earlier. SSH may still take passwords on OpenSSH before 8.7, or be open to any address, and firewalld may not start with the server. With firewalld and Docker Engine 28.2.0 to 28.3.2, published ports may have been open. Keep your session open, and follow sections 1 and 2 of the newest version whole and in their order.

Changes in 3 guides: `cloud-firewalls.md`, `exposure-index.md`, `host.md`.

## 1.1.8 (2026-12-29)

Act if you made RabbitMQ users with `rabbitmq.md` of release 1.1.7 or earlier: one can have a password that the guide printed, or guest may still be there. Run the check for the earlier block in that guide. Act too if you run mongo-express (`admin-uis.md`): the public login admin with pass may still work, and its image has a public session secret. Try the three logins and set your own secret.

Changes in 3 guides: `admin-uis.md`, `rabbitmq.md`, `self-hosted-ci-runners.md`.

## 1.1.7 (2026-12-28)

Act if you run Dify, with or without our guide (`agent-builders.md`): its first passwords and keys are public. Up to Dify 1.14.0 that includes the key that signs logins, so others may sign in as you. Follow the part for a Dify that already runs. Act too if others could reach your Flowise, which gets no more fixes: close it to them and replace every secret that it held or could reach.

Guides whose sources were read at newer versions:

- `agent-builders.md`: Dify plugin daemon 0.6.10 to 0.6.17; LibreChat 0.7.7 to 0.8.9

Other changes in 2 guides: `exposure-index.md`, `sqlite.md`.

## 1.1.5 (2026-12-27)

Act if docker run with --env-file, or systemd with EnvironmentFile, loaded a settings block of release 1.1.4 or earlier for mongo-express (`admin-uis.md`), Open WebUI (`open-webui.md`), n8n (`n8n.md`) or Laravel (`php.md`). The login or HTTPS may be off, or debug pages on, and Open WebUI may have an administrator with the password admin. Run the check in each guide that fits.

Changes in 5 guides: `admin-uis.md`, `exposure-index.md`, `n8n.md`, `open-webui.md`, `php.md`.

## 1.1.4 (2026-12-26)

Changes in 1 guide: `host.md`.

## 1.1.3 (2026-12-14)

No guide changes are listed for this release.

## 1.1.2 (2026-12-13)

Changes in 106 guides.

## 1.1.1 (2026-12-12)

Changes in 2 guides: `cloudflare.md`, `self-hosted-idp.md`.

## 1.1.0 (2026-12-11)

Act if you run Kafka Connect or Schema Registry (`kafka.md`): without a change, whoever reaches the Connect port can run code on its workers, and the registry listens on every address. Act too if you use Google Cloud's default network (`cloud-firewalls.md`): it opens port 3389 to every address. If you used our webroot command (`free-certificates.md`), update Certbot to 5.10.0 before it renews.

Guides added, with versions their sources were read at:

- Nextcloud (`nextcloud.md`): Nextcloud 35.0.3
- Post-quantum key exchange for TLS and SSH (`post-quantum.md`): OpenSSL 4.1.1; Go 1.27.4; Caddy 2.11.9; Traefik 3.8.0; nginx 1.31.10; and 3 more
- WireGuard (`wireguard.md`): wireguard-tools 1.0.20260223; Linux kernel 7.3.7

Guides whose sources were read at newer versions:

- `cloudflare.md`: cloudflared 2026.9.3 to 2026.11.2
- `docker.md`: Caddy 2.11.4 to 2.11.9; Traefik 3.5.0 to 3.8.0
- `free-certificates.md`: Certbot and Certbot Cloudflare DNS plugin 2.3.0 to 5.10.0; Caddy 2.11.4 to 2.11.9; OpenSSL 3.0 to 4.1, 3.0.22 to 4.1.1; curl 8.12.1 to 8.23.0; and 1 more
- `go.md`: Go 1.27.0 to 1.27.4
- `haproxy.md`: HAProxy 3.0 to 3.5.0
- `headers.md`: Caddy 2.11.4 to 2.11.9
- `host.md`: OpenSSH 9.9p2 to 10.6p2
- `low-code-builders.md`: Appsmith 2.4.1 to 2.7.2
- `mlflow.md`: Caddy 2.11.4 to 2.11.9
- `n8n.md`: n8n 2.47.2 to 3.4.2
- `nginx.md`: nginx 1.26.3 to 1.31.10
- `nodejs.md`: Node.js 26.13.0 to 26.14.0
- `python.md`: Python 3.14.10 to 3.15.2; OpenSSL 4.0.3 to 4.1.1
- `ray.md`: Ray 2.58.0 to 2.58.2; KubeRay chart 1.7.0 to 1.7.3
- `realtime-webhooks.md`: Caddy 2.11.4 to 2.11.9
- `search-engines.md`: Meilisearch 1.53.2 to 1.53.3; Caddy 2.11.4 to 2.11.9
- `streamlit.md`: Caddy 2.11.4 to 2.11.9
- `traefik.md`: Traefik 3.7 to 3.8, 3.7.17 to 3.8.0
- `web-exposure.md`: Caddy 2.11.4 to 2.11.9

Other changes in 85 guides.
