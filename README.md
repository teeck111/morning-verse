# Morning Verse

A free, serverless poetry site and daily 5:00 AM Mountain Time text-message delivery system powered by **GitHub Pages**, **GitHub Actions**, **[PoetryDB](https://poetrydb.org)**, and **free carrier email-to-SMS/MMS gateways**.

## How It Works

1. **5:00 AM MT Schedule (DST-Aware):**
   - [`.github/workflows/daily-poem.yml`](.github/workflows/daily-poem.yml) triggers at both `11:00 UTC` (5:00 AM MDT) and `12:00 UTC` (5:00 AM MST).
   - [`scripts/send_poem.py`](scripts/send_poem.py) checks `America/Denver` time and only sends during the `05:xx` hour (so you only get one text per day, year-round).
2. **Free Poetry API:**
   - Fetches a poem from `https://poetrydb.org/random/1` (preferring poems up to 28 lines that haven't appeared in `data/archive.json` yet).
3. **Free Texting via Email:**
   - Sends the poem over SMTP (e.g., Gmail App Password) to your phone carrier's email-to-SMS/MMS address.
4. **Static Website on GitHub Pages:**
   - Commits `data/today.json` and `data/archive.json` back to the repo so the website always displays the exact poem texted that morning, plus a searchable archive and a live **Read Random Poem** button.

---

## Setup Guide

### 1. Find Your Carrier's Email-to-SMS/MMS Address

Replace `1234567890` with your 10-digit US/Canada phone number (MMS gateways are recommended because poems can exceed 160 characters):

| Carrier | Recommended (MMS) | SMS-only |
|---|---|---|
| **Verizon** | `1234567890@vzwpix.com` | `1234567890@vtext.com` |
| **AT&T** | `1234567890@mms.att.net` | `1234567890@txt.att.net` |
| **T-Mobile** | `1234567890@tmomail.net` | `1234567890@tmomail.net` |
| **Google Fi** | `1234567890@msg.fi.google.com` | `1234567890@msg.fi.google.com` |
| **Mint Mobile** | `1234567890@tmomail.net` | `1234567890@tmomail.net` |

> Tip: Test your gateway address by sending it a quick email from your personal inbox first to confirm it arrives as a text on your phone.

### 2. Create a Free Gmail App Password (for SMTP)

1. Turn on **2-Step Verification** on your Google account.
2. Visit **Google Account → Security → App passwords** and generate an app password (16 characters).
3. You'll use your Gmail address as `SMTP_USER` and the 16-character app password as `SMTP_PASS`.

### 3. Push to GitHub & Add Repository Secrets

Create a new GitHub repository, push this folder, and add the following under **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Required | Example / Notes |
|---|---|---|
| `SMTP_USER` | Yes | `yourname@gmail.com` |
| `SMTP_PASS` | Yes | Your 16-char Gmail App Password |
| `RECIPIENT_EMAIL` | Yes | `1234567890@vzwpix.com` (comma-separated for multiple) |
| `SMTP_HOST` | No | Defaults to `smtp.gmail.com` |
| `SMTP_PORT` | No | Defaults to `587` |
| `SITE_URL` | No | e.g. `https://yourusername.github.io/morning-verse/` (appended to truncated poems) |
| `POEM_MAX_CHARS` | No | Defaults to `1200` |

### 4. Enable GitHub Pages

1. Go to **Settings → Pages** in your GitHub repo.
2. Under **Build and deployment**, choose **Deploy from a branch** → `main` → `/ (root)`.
3. Save. Your site will be live at `https://<username>.github.io/<repo>/`.

### 5. Test Immediately

Go to **Actions → Daily 5 AM MT Poem → Run workflow** to send yourself a test poem right away.

---

## Local Testing

```bash
# Preview the formatted text without sending an email or modifying files
python3 scripts/send_poem.py --dry-run --force --no-fetch

# Preview the website locally
python3 -m http.server 8000
```
