# CN Project 01: Secure Full-Stack Web Application

**Course:** Data Communication and Computer Networks Lab, ITU
**Instructor:** Mr Zeeshan Ali

A three-tier web application (ITU Hostel Management System) deployed first on two
virtual machines and then in Docker containers. The main goal of the project is to
observe, secure and explain the network the application runs on.

## Team

| Partner | Roll No | GitHub |
|---|---|---|
| Hassan Raza | BSCS25077 | hassanawan4152-droid |
| Syed Muhammad Anas (Partner A) | BSCS25131 | --- |

Subnet: `192.168.31.0/24` (from Partner A's roll number).

## Architecture

```
Client (192.168.31.1)
   | HTTPS :443
   v
VM1  bscs25131-web   192.168.31.10   Nginx + React build, TLS, login rate limit
   | HTTP :8000  (proxy_pass http://api.lab.local:8000)
   v
VM2  bscs25131-api   192.168.31.20   Flask + Gunicorn (systemd), MySQL on 127.0.0.1
```

Part 5 runs the same stack on a third VM, `bscs25131-docker` (192.168.31.30), as three
containers (`web`, `api`, `db`) on the user-defined bridge network `lab-net`. Only port
443 of the `web` container is published.

| Hostname | IP | Role |
|---|---|---|
| bscs25131-web | 192.168.31.10/24 | Nginx and React frontend |
| bscs25131-api | 192.168.31.20/24 | Flask API and MySQL |
| bscs25131-docker | 192.168.31.30/24 | Docker host (Part 5) |

## Technology

- **Frontend:** React, built with `npm run build` and served by Nginx
- **Backend:** Flask, Gunicorn, systemd service `api.service`
- **Database:** MySQL 8 (database `appdb`, user `appuser@localhost`)
- **Security:** JWT in HttpOnly/Secure/SameSite cookies, CSRF token, roles (user/admin),
  bcrypt password hashing, Fernet (AES) encryption of the guardian phone number
- **Network:** TLS 1.2/1.3 with a self-signed certificate, UFW (default deny), Nginx
  `limit_req` on the login route (5 requests/minute, burst 3, status 429)
- **Containers:** Docker Engine and Docker Compose

## API

All routes are under `/api/v1/`.

| Method | Route | Purpose |
|---|---|---|
| GET | `/health` | Backend hostname, IP and database status |
| POST | `/auth/register` | Create a user |
| POST | `/auth/login` | Log in, sets the JWT and CSRF cookies |
| GET | `/auth/me` | Current user and role |
| GET / POST | `/records` | List records (admin) / submit an application |
| DELETE | `/records/<id>` | Delete a record (admin) |

## Repository layout

```
.
├── README.md
├── frontend/              React source code (no node_modules, no build output)
├── backend/               Flask API (app.py), requirements.txt, api.service (VM2)
├── nginx/                 vm1-lab.conf (VM1) and docker-default.conf (Docker)
├── docker/                docker-compose.yml, backend Dockerfile, nginx config, .env.example
└── ufw/                   ufw status output from both VMs (ufw-web.txt, ufw-api.txt)
```

## Secrets

No real secrets are stored in this repository. `JWT_SECRET_KEY`, `ENCRYPTION_KEY` and
`DB_PASSWORD` are read from environment variables. Copy `.env.example` to `.env` and fill
in your own values. Private keys (`*.key`), `.env` files, `node_modules` and virtual
environments are excluded through `.gitignore`.

## How to run

**VM deployment**

1. Configure static IPs with netplan (enp0s8: 192.168.31.10/24 on VM1, 192.168.31.20/24
   on VM2), and add `192.168.31.20 api.lab.local` to `/etc/hosts` on VM1.
2. VM2: install MySQL (bind to `127.0.0.1`), create `appdb` and `appuser`, put the
   secrets in a `.env` file, then run the backend with `sudo systemctl enable --now api`
   (`backend/api.service`).
3. VM1: copy the React build to `/var/www/app`, use `nginx/vm1-lab.conf` as
   `/etc/nginx/sites-available/lab`, create the self-signed certificate with `openssl req -x509`
   (CN and SAN with the hostname and 192.168.31.10), then reload Nginx.
4. Enable UFW on both VMs with default deny and the rules shown in `ufw/`.

**Docker deployment (on bscs25131-docker)**

```bash
cd docker
cp .env.example .env      # fill in your own values
docker compose up -d --build
curl -k https://localhost/api/v1/health
```

## Contributions

**Hassan Raza (BSCS25077)**
- React frontend (registration, login, room application form and record list)
- Nginx reverse proxy with the login rate limit
- TLS certificate and handshake verification (Part 3)
- UFW rules, nmap and nc tests (Part 4)
- Part 6: injected Faults 1 to 3, fixed Faults 4 to 6

**Syed Muhammad Anas (BSCS25131)**
- 192.168.31.0/24 network and static netplan addresses
- Flask API (JWT cookies, roles, password hashing, encryption at rest) and MySQL setup (Parts 1 and 2)
- Docker Compose deployment on bscs25131-docker (Part 5)
- Part 6: injected Faults 4 to 6, fixed Faults 1 to 3
