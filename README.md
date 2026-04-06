# readbot

Readbot pulls newsletter emails from Gmail into Firestore and serves a simple browser-based reader on Firebase Hosting.

## Overview

This repository has two parts:

- `newsletter-fetcher/`: a Python HTTP function that reads Gmail messages with the `Newsletters` label, stores them in Firestore, and updates a checkpoint so only newer messages are fetched next time.
- `newsletter-webapp/`: a static Firebase Hosting site that lists stored newsletters and opens each one in a reader view.

Current Google project values in the code point at `readbot-486010`.

## How It Works

1. The fetcher receives an HTTP request.
2. It reads Gmail OAuth credentials from Google Secret Manager.
3. It queries Gmail for messages with the `Newsletters` label, optionally filtered by the last saved timestamp.
4. It stores each message in the Firestore `newsletters` collection.
5. It updates `meta/checkpoint` with the newest processed timestamp.
6. The web app reads Firestore directly and renders the stored messages.

## Repository Layout

```text
.
├── newsletter-fetcher/
│   ├── main.py
│   ├── pyproject.toml
│   └── uv.lock
└── newsletter-webapp/
    ├── firebase.json
    └── public/
        ├── index.html
        ├── index.css
        └── reader.html
```

## Requirements

- Python 3.12+
- A Google Cloud project with:
  - Gmail API enabled
  - Firestore enabled
  - Secret Manager enabled
- A Firebase project/Hosting site
- A Gmail account with a `Newsletters` label

## Required Secrets

The fetcher expects these Secret Manager secrets:

- `gmail-client-id`
- `gmail-client-secret`
- `gmail-refresh-token`

These are used to build Gmail API credentials with read-only access.

## Firestore Data Model

Collections used by the current app:

- `newsletters/{messageId}`
- `meta/checkpoint`

Each newsletter document stores fields such as:

- `subject`
- `sender`
- `date`
- `snippet`
- `content`
- `timestamp`
- `created_at`

## Local Development

### Fetcher

From `newsletter-fetcher/`:

```bash
uv sync
uv run functions-framework --target newsletter_fetcher --debug
```

The function depends on Google Cloud credentials with access to Firestore and Secret Manager.

### Web App

The frontend is plain static HTML/CSS/JS in `newsletter-webapp/public/`.

For a quick local preview, serve that directory with any static file server. Example:

```bash
cd newsletter-webapp/public
python3 -m http.server 8000
```

If you want to match production hosting more closely, use Firebase Hosting from `newsletter-webapp/`.

## Deployment Notes

### Fetcher

Deploy `newsletter-fetcher/main.py` as an HTTP-triggered Python function. The entry point is:

```text
newsletter_fetcher
```

Make sure the deployed runtime can access:

- Firestore
- Secret Manager
- Gmail API credentials stored in the project secrets

### Web App

Deploy from `newsletter-webapp/` using Firebase Hosting. The configured public directory is `public/`.

## Notes

- The web app connects directly to Firestore from the browser using the Firebase web SDK.
- `reader.html` expects a newsletter document ID in the `id` query parameter.
- The site uses Firebase App Check in both list and reader views.
