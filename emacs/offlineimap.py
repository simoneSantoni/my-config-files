"""Credential helpers for OfflineIMAP."""

from pathlib import Path


def gmail_app_password():
    """Return the Gmail App Password from its private local file."""
    return Path("~/.keys/emacs_stellaris16.txt").expanduser().read_text().strip()


# --- Python 3.15 / OpenSSL 4 compatibility shim (Fedora 45) ------------------
# OfflineIMAP 8.0.2's bundled imaplib2 builds a table of TLS versions on every
# connection and reads ssl.PROTOCOL_TLSv1 unconditionally. Fedora 45's Python
# no longer defines that constant, so each sync died before connecting with
# "module 'ssl' has no attribute 'PROTOCOL_TLSv1'" (mu4e: "update status
# returned non zero"). OfflineIMAP executes this file in its own process before
# it opens any connection, so defining the name here is enough.
#
# The alias is the auto-negotiating PROTOCOL_TLS, not a real TLS 1.0 pin: the
# entry is only ever *selected* if offlineimaprc sets `ssl_version = tls1`,
# which it does not, and even then this would negotiate the best version the
# server offers. Remove once the offlineimap rpm no longer references it.
import ssl

if not hasattr(ssl, "PROTOCOL_TLSv1"):
    ssl.PROTOCOL_TLSv1 = ssl.PROTOCOL_TLS
