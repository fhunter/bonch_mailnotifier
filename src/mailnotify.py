#!/usr/bin/env python3
# vim: set fileencoding=utf8 :

import sys
import os
import signal
import gssapi
from imapclient import IMAPClient
from PyQt5 import QtGui, QtCore, QtWidgets

IMAP_HOST = "mail.pivt.spbgut.ru"

def gssapi_callback(challenge: bytes, ctx: gssapi.SecurityContext) -> bytes:
    if not ctx.complete:
        out_token = ctx.step(challenge if challenge else None)
        return out_token if out_token else b""
    ctx.unwrap(challenge)
    return ctx.wrap(b"\x01\x00\x00\x00", encrypt=False).message

def totals(datalist):
    full = sum(i["full"] for i in datalist.values())
    unread = sum(i["unread"] for i in datalist.values())
    return (unread, full)

def fetch_imap(host):
    service_name = gssapi.Name(f"imap@{host}", gssapi.NameType.hostbased_service)
    ctx = gssapi.SecurityContext(name=service_name, usage="initiate")
    result = (None, None)
    with IMAPClient(host, ssl=True) as client:
        # Authenticate via the underlying imaplib connection using GSSAPI
        client._imap.authenticate("GSSAPI", lambda ch: gssapi_callback(ch, ctx))

        # Fetch counts for specific folders cleanly
        statuses = [
            client.folder_status(
                folder,
                ["MESSAGES", "UNSEEN"]
                ) for _, _, folder in client.list_folders()
            ]
        result=[0,0]
        t=[b"MESSAGES",b"UNSEEN"]
        for i in statuses:
            for k in enumerate(t):
                result[k[0]]=result[k[0]]+ i[k[1]]
    return result


class SystemTrayIcon(QtWidgets.QSystemTrayIcon):

    def __init__(self, icon, parent=None):
        QtWidgets.QSystemTrayIcon.__init__(self, icon, parent)
        self.activated.connect(self.clicked)
        self.menu = QtWidgets.QMenu(parent)
        exit_action = self.menu.addAction(QtGui.QIcon.fromTheme("application-exit"), "Exit")
        exit_action.triggered.connect(quit)
        self.setContextMenu(self.menu)
        self.maildir = os.environ["HOME"] + "/Maildir"
        self.timer = QtCore.QTimer()
        self.timer.timeout.connect(self.read_mail)
        self.mails = None
        self.tool_tip = ""
        self.unread_icon = QtGui.QIcon.fromTheme("mail-message-new")
        self.normal_icon = QtGui.QIcon.fromTheme("mail-read")
        self.read_mail()
        self.timer.start(5*60*1000) # Every 5 minutes - recheck the mailbox

    def update_tooltip(self):
        self.setToolTip(self.tool_tip)

    def clicked(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.Trigger:
            os.system("xdg-open https://mail.pivt.spbgut.ru/")

    def update_icon(self):
        if self.mails:
            unread = self.mails[1]
        else:
            unread = 0
        if unread == 0:
            self.setIcon(self.normal_icon)
        else:
            self.setIcon(self.unread_icon)

    def update_quota_menu(self):
        if self.mails:
            self.tool_tip = f"Непрочтённых {self.mails[1]} из {self.mails[0]} писем"
        else:
            self.tool_tip = "Нет данных"

    def read_mail(self):
        self.mails = fetch_imap(IMAP_HOST)
        self.update_quota_menu()
        self.update_icon()
        self.update_tooltip()

def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    app = QtWidgets.QApplication(sys.argv)

    main_widget = QtWidgets.QWidget()
    tray_icon = SystemTrayIcon(QtGui.QIcon.fromTheme("mail-read"), main_widget)

    tray_icon.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
