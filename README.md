# UK Government Bid System

Finds AI and data-related UK public contracts, stores them, and ranks them for bid decisions.

## Layout

- `ingest/ingest.py` pulls Find a Tender notices (OCDS) and stores AI/data matches in SQLite.
- `ingest/score.py` ranks open notices by fit, value, and deadline.
- `.github/workflows/deploy.yml` syncs the backend to Contabo on push to `main`.
- `dashboard/` (to add) is the Next.js front end deployed on Vercel.

## 1. Verify the data source first

The Find a Tender API URL and parameters in `ingest.py` must be checked against the current developer documentation on gov.uk before the first run. The OCDS structure can also differ slightly between notice types, so inspect a few real records and adjust `extract()`.

## 2. Contabo server (via Termius)

```bash
sudo adduser --disabled-password bids
sudo mkdir -p /opt/uk-bid-system/data && sudo chown -R bids:bids /opt/uk-bid-system
sudo apt update && sudo apt install -y python3-venv ufw fail2ban
sudo ufw allow OpenSSH && sudo ufw enable
```

Disable password SSH login in `/etc/ssh/sshd_config` (`PasswordAuthentication no`), then restart SSH. Add your public key for the `bids` user.

Add the daily job for the `bids` user with `crontab -e`:

```
0 6 * * * cd /opt/uk-bid-system && .venv/bin/python ingest/ingest.py >> logs/ingest.log 2>&1
```

## 3. GitHub secrets

In the repo settings, add `CONTABO_HOST`, `CONTABO_USER` (`bids`), and `CONTABO_SSH_KEY` (a private key used only for deployment).

## 4. Vercel

Import the GitHub repo, set the root directory to `dashboard/` once it exists, and add any API token the dashboard needs to reach the Contabo API.

## 5. Security notes

Keep the database off public ports. Only the dashboard's API should be exposed, behind a token and HTTPS (Caddy or Nginx with Let's Encrypt). Store drafted bid responses and pricing as sensitive data. Keep API keys in environment variables or GitHub secrets, never in the repo.
