# AI Medical Review - Odoo

Odoo 18 project for an AI-assisted medical triage dashboard.

## Structure

```text
medical-odoo/
├── docker-compose.yml
├── odoo.conf
└── addons/
    └── medical_triage/
```

## Installation

Requirements:

- Docker
- Docker Compose

Clone the repository:

```bash
git clone https://github.com/ntdbouque/Odoo-Doctor-Dashboard.git
cd Odoo-Doctor-Dashboard
```

Start Odoo and PostgreSQL:

```bash
docker compose up -d
```

Create or open the Odoo database:

```text
http://localhost:8069
```

Use this database name:

```text
odoo_medical
```

Install the custom module:

1. Open Odoo Apps.
2. Search for `AI Medical Review`.
3. Click Install.

If the module already exists and you need to reload code changes:

```bash
docker exec odoo-medical-web odoo -d odoo_medical -u medical_triage --stop-after-init
docker restart odoo-medical-web
```

## Run

```bash
docker compose up -d
```

Open:

```text
http://localhost:8069
```

## Update Module

```bash
docker exec odoo-medical-web odoo -d odoo_medical -u medical_triage --stop-after-init
docker restart odoo-medical-web
```

For this clean project, the Odoo database is:

```text
odoo_medical
```

## Main Module

`addons/medical_triage` contains:

- Patient profile extension on `res.partner`
- Health records
- AI review cases
- Medical dashboard
- Supabase PostgreSQL sync
