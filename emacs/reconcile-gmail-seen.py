#!/usr/bin/python3
"""Refresh cached Maildir Seen flags outside OfflineIMAP's maxage window.

Gmail is read-only (EXAMINE and UID SEARCH only). No mail is downloaded or sent.
Run after OfflineIMAP; update its status cache alongside local filename flags so
subsequent syncs do not treat this repair as a local change to upload.
"""
import argparse
import json
import os
import sys
from pathlib import Path
import time

# The config repository also contains offlineimap.py (authentication helpers).
# Do not let that sibling file shadow the installed OfflineIMAP package.
sys.path = [p for p in sys.path
            if Path(p or os.getcwd()).resolve() != Path(__file__).resolve().parent]

from offlineimap.CustomConfig import CustomConfigParser
from offlineimap.accounts import Account
from offlineimap.repository import Repository
from offlineimap.ui import setglobalui
from offlineimap.ui.Noninteractive import Quiet


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    config = CustomConfigParser()
    config.read(os.path.expanduser('~/.offlineimaprc'))
    config.set('general', 'dry-run', 'False')
    config.set('general', 'ignore-keyring', 'False')
    config.set('general', 'update-keyring', 'False')
    ui = Quiet(config)
    setglobalui(ui)
    account = Account(config, 'Gmail')
    ui.registerthread(account)
    remote = Repository(account, 'remote')
    local = Repository(account, 'local')
    status = Repository(account, 'status')
    cutoff = time.time() - account.getconfint('maxage', 30) * 86400
    total = 0
    journal = None
    try:
        for rf in remote.getfolders():
            if not rf.sync_this:
                continue
            name = rf.getvisiblename().replace(remote.getsep(), local.getsep())
            lf = local.getfolder(name)
            lf.cachemessagelist()
            # Normal OfflineIMAP handles recent mail, including local read edits.
            candidates = [uid for uid, msg in lf.getmessagelist().items()
                          if uid > 0 and msg.get('time', 0) < cutoff]
            if not candidates:
                continue
            connection = remote.imapserver.acquireconnection()
            try:
                typ, _ = connection.select(rf.getfullIMAPname(), readonly=True, force=True)
                if typ != 'OK':
                    raise RuntimeError('Cannot examine ' + name)
                _, value = connection.response('UIDVALIDITY')
                validity = int(value[-1])
                if validity != rf.get_saveduidvalidity():
                    raise RuntimeError('UIDVALIDITY changed for ' + name)
                typ, data = connection.uid('SEARCH', None, 'UNSEEN')
                if typ != 'OK':
                    raise RuntimeError('Unread search failed for ' + name)
                unread = {int(uid) for item in data if item for uid in item.split()}
            finally:
                remote.imapserver.releaseconnection(connection)
            sf = status.getfolder(name)
            sf.openfiles()
            try:
                sf.cachemessagelist()
                changed = pending = 0
                for uid in candidates:
                    old = set(lf.getmessageflags(uid))
                    if sf.uidexists(uid) and old != set(sf.getmessageflags(uid)):
                        pending += 1
                        continue
                    new = old - {'S'} if uid in unread else old | {'S'}
                    if old == new:
                        continue
                    changed += 1
                    if args.apply:
                        if journal is None:
                            directory = Path.home() / '.local/state/gmail-seen-reconciliation'
                            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
                            journal = (directory / (time.strftime('%Y%m%d-%H%M%S') + '.jsonl')).open('x')
                            os.chmod(journal.name, 0o600)
                        journal.write(json.dumps({'folder': name, 'uid': uid,
                                                  'old': sorted(old), 'new': sorted(new)})+'\n')
                        journal.flush()
                        lf.savemessageflags(uid, new)
                        if sf.uidexists(uid):
                            sf.savemessageflags(uid, new)
                total += changed
                print(f'{name}: {changed} stale Seen flags' +
                      (f'; preserved {pending} pending local edits' if pending else ''), flush=True)
            finally:
                sf.closefiles()
    finally:
        remote.dropconnections()
        if journal:
            journal.close()
    print(f'{"Reconciled" if args.apply else "Would reconcile"} {total} cached message copies.', flush=True)


if __name__ == '__main__':
    main()
