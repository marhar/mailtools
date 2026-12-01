#!/usr/bin/env python3
# /// script
# requires-python = ">=3.14"
# ///
"""
# Read all rcgroups.com content from email notifications.

## Enable IMAP in Gmail:

- Go to your Gmail account settings.
- Under the "Forwarding and POP/IMAP" tab, enable IMAP access.
- Create App Password

https://knowledge.workspace.google.com/kb/how-to-create-app-passwords-000009237
https://myaccount.google.com/apppasswords

## Forum

https://www.rcgroups.com/forums/forumdisplay.php?f=172

## Thread

https://www.rcgroups.com/forums/showthread.php?t=3496155

Append this: `&goto=newpost`
"""

import argparse
import imaplib
import email
import os
import re
import subprocess
import time

# Account credentials and IMAP host from environment variables.
# TODO: manage these with direnv (.envrc, gitignored; see env.example).
username = os.environ["RCMAIL_USER"]        # e.g. foo@gmail.com
app_password = os.environ["RCMAIL_PASSWD"]  # e.g. "aaaa bbbb cccc dddd"
imap_host = os.environ["RCMAIL_IMAP"]       # e.g. imap.gmail.com

# Settings

rcgroups_folder = "[Gmail]/rcgroups"
#rcgroups_folder = "test2"
delete_after_processing=True
chunk_size = 500  # message ids per FETCH/STORE command

# (kind, marker text in body, URL regex, suffix appended when opening)
PATTERNS = [
    ("F", "You are subscribed to the forum",
     re.compile(r'https://www\.rcgroups\.com/forums/forumdisplay\.php\?f=(\d+)'), ""),
    ("T", "You are subscribed to the thread",
     re.compile(r'https://www\.rcgroups\.com/forums/showthread\.php\?t=(\d+)'), "&goto=newpost"),
]

def chunks(seq, n=chunk_size):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]

def decode_email_body(part):
    """Decode using the declared charset (default UTF-8), falling back to latin-1."""
    payload = part.get_payload(decode=True) or b""
    try:
        return payload.decode(part.get_content_charset() or "utf-8")
    except (UnicodeDecodeError, LookupError):
        return payload.decode("latin-1")  # never fails

def open_url_in_browser(url, delay=0.5):
    """Open the URL in a browser.  Currently Mac-specific."""
    subprocess.run(["open", url])
    time.sleep(delay)

def message_body(msg):
    """Return the first text/plain part (or the whole body if not multipart)."""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                return decode_email_body(part)
        return ""
    return decode_email_body(msg)

def extract_url(body):
    """Return (kind, id, url) for the first subscription URL in body, or None."""
    for kind, marker, rx, suffix in PATTERNS:
        if marker in body:
            m = rx.search(body)
            if m:
                return kind, m.group(1), m.group(0) + suffix
    return None

def fetch_all(mail, email_ids):
    """Fetch full messages in batches without setting \\Seen. Returns {id: bytes}."""
    out = {}
    for batch in chunks(email_ids):
        status, data = mail.fetch(b",".join(batch).decode(), "(BODY.PEEK[])")
        for item in data:
            if isinstance(item, tuple):
                out[item[0].split()[0]] = item[1]
    return out

def main():
    """Main program."""
    ap = argparse.ArgumentParser(description="Open rcgroups notification links.")
    ap.add_argument("-n", "--limit", type=int, help="process only the first N messages")
    ap.add_argument("--no-delete", action="store_true", help="don't delete processed messages")
    args = ap.parse_args()
    delete = delete_after_processing and not args.no_delete

    mail = imaplib.IMAP4_SSL(imap_host)
    mail.login(username, app_password)

    mail.select(rcgroups_folder)

    # Search for all emails in the selected mailbox
    status, messages = mail.search(None, "ALL")

    # Convert messages to a list of email IDs
    email_ids = messages[0].split()
    print(f"Total emails in {rcgroups_folder}: {len(email_ids)}")
    if args.limit is not None:
        email_ids = email_ids[:args.limit]
        print(f"Processing first {len(email_ids)}")

    raw = fetch_all(mail, email_ids)

    # Dedup: first occurrence of each (kind, id) wins; all matches get deleted.
    unique = {}
    to_delete = []
    for email_id in email_ids:
        data = raw.get(email_id)
        if data is None:
            continue
        hit = extract_url(message_body(email.message_from_bytes(data)))
        if hit is None:
            continue
        kind, id_, url = hit
        unique.setdefault((kind, id_), url)
        to_delete.append(email_id)

    nthreads = sum(1 for k, _ in unique if k == "T")
    print(f"{len(email_ids)} messages, {len(unique)} unique "
          f"({nthreads} threads, {len(unique) - nthreads} forums), "
          f"{len(to_delete) - len(unique)} dupes, "
          f"{len(email_ids) - len(to_delete)} unmatched")

    for i, ((kind, _), url) in enumerate(unique.items(), start=1):
        print(f"{i}/{len(unique)} {kind} {url}")
        open_url_in_browser(url)

    if delete:
        for batch in chunks(to_delete):
            mail.store(b",".join(batch).decode(), "+FLAGS", "\\Deleted")

    # Close the connection (expunges \\Deleted) and logout
    mail.close()
    mail.logout()

if __name__ == "__main__":
    main()
