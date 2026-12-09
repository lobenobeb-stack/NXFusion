"""Add a local transport self-test button without altering game networking."""
import ast
import network

ANCHOR = '        network_layout.addWidget(self.nxfusion_network_choice)'
ADD = '''
        room_test_btn = QPushButton('Test private room transport')
        room_test_btn.setToolTip('Local loopback diagnostic only; does not connect to game services.')
        def start_room_test():
            from PySide6.QtCore import QProcess
            from PySide6.QtWidgets import QMessageBox
            import os, sys
            test_path = os.environ.get('NXFUSION_ROOM_TEST', '')
            if not os.path.isfile(test_path):
                QMessageBox.warning(self, 'NXFusion Network', 'Install the room prototype from the updated source first.')
                return
            room_test_btn.setEnabled(False)
            proc = QProcess(self)
            proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
            self._nxfusion_room_test_process = proc
            def finished(code, status):
                room_test_btn.setEnabled(True)
                message = bytes(proc.readAllStandardOutput()).decode('utf-8', errors='replace')[:4000]
                QMessageBox.information(self, 'NXFusion local transport test', message or ('Process exit: ' + str(code)))
                proc.deleteLater()
            def failed(error):
                if error == QProcess.ProcessError.FailedToStart:
                    room_test_btn.setEnabled(True)
                    QMessageBox.warning(self, 'NXFusion Network', 'Could not start the local diagnostic.')
                    proc.deleteLater()
            proc.finished.connect(finished)
            proc.errorOccurred.connect(failed)
            proc.start(sys.executable, [test_path, '--self-test'])
        room_test_btn.clicked.connect(start_room_test)
        network_layout.addWidget(room_test_btn)
'''
OLD_ACCEPT=network.ACCEPT_NEW
NEW_ACCEPT=OLD_ACCEPT[:-1]+', brand_network_base(rel, original)]'
BRAND_ADD='''# Independent local room diagnostic; game sockets remain upstream.
brand_network_base = brand


def brand(path, s):
    s = brand_network_base(path, s)
    if path.endswith('/ui.py'):
        anchor = '''+repr(ANCHOR)+'''
        if s.count(anchor) != 1:
            raise ValueError('Unexpected room diagnostic UI anchor')
        s = s.replace(anchor, anchor + '''+repr(ADD)+''', 1)
        ast.parse(s)
    return s


'''
ENV_ANCHOR="    call([gui_python(),'-m','nspb_qt'],cwd=ROOT/'frontend-qt',env=env)"
ENV_NEW="    env['NXFUSION_ROOM_TEST'] = str(BASE/'fusion_room.py')\n"+ENV_ANCHOR

def transform(s):
    s=network.exact(s,network.BRAND_ANCHOR,BRAND_ADD+network.BRAND_ANCHOR)
    s=network.exact(s,OLD_ACCEPT,NEW_ACCEPT)
    s=network.exact(s,ENV_ANCHOR,ENV_NEW)
    ast.parse(s)
    return s
