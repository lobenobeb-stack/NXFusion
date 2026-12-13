"""Studio's opt-in network page. All Tk work stays on the event loop."""
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from .network import export_game_network
from .online import lookup


def network_page(ui):
    ui.header('Network', 'Profile lookup, Mobile pairing and game connections')
    panel = ui.palette[1]

    def card(title, hint):
        frame = tk.Frame(ui.content, bg=panel, padx=16, pady=14)
        frame.pack(fill='x', padx=25, pady=5)
        ui.label(frame, title, 13, bold=True, bg=panel).pack(anchor='w')
        ui.label(frame, hint, 10, True, bg=panel, wraplength=660, justify='left').pack(anchor='w', pady=6)
        return frame

    def row(parent):
        bar = tk.Frame(parent, bg=panel)
        bar.pack(fill='x')
        return bar

    def entry(parent, text, width):
        field = tk.Entry(parent, width=width, bg=ui.palette[2], fg=ui.palette[4],
                         insertbackground=ui.palette[4], relief='flat')
        field.insert(0, text)
        field.pack(side='left', ipady=6, padx=(0, 8))
        return field

    info = card('Profiles and releases', 'Check the public NXNative version table and NXFusion releases on GitHub. An optional base title ID stays on this computer. Listing does not confirm gameplay.')
    bar = row(info)
    title = entry(bar, ui.vars['Title ID'].get(), 21)

    def check():
        value = title.get()
        def work():
            text = lookup(value)
            ui.events.put(('lookup', text))
            return text, None
        ui.run('Checking public profiles and releases', work)

    ui.button(bar, 'Check now', check, True).pack(side='left')
    ui.button(bar, 'Releases ↗', lambda: webbrowser.open('https://github.com/lobenobeb-stack/NXFusion/releases')).pack(side='left', padx=6)
    ui.label(info, '', 10, bg=panel, textvariable=ui.online_result, justify='left', wraplength=650).pack(anchor='w')

    host = card('Pair NXFusion Mobile', 'Enter this computer’s private Wi-Fi IPv4 address. Paste the private code into Mobile settings. A phone can see job status and request your selected build. Each request needs approval here. Pairing ends after 30 minutes.')
    bar = row(host)
    address = entry(bar, '', 18)
    if ui.companion:
        address.insert(0, ui.companion.server_address[0])
        address.configure(state='readonly')
        ui.button(bar, 'Stop pairing', lambda: stop(ui)).pack(side='left')
        code = entry(row(host), ui.companion.pairing, 75)
        code.configure(state='readonly', readonlybackground=ui.palette[2])
        code.bind('<Button-1>', lambda _: code.after_idle(lambda: code.selection_range(0, tk.END)))
    else:
        def start():
            try:
                from .companion import Companion
                ui.companion = Companion(address.get().strip(), ui.events)
                if ui.running:
                    ui.companion.set_state('working')
                ui.show('Network')
            except (ImportError, OSError, ValueError) as error:
                messagebox.showerror('Cannot start pairing', str(error))
        ui.button(bar, 'Start pairing', start).pack(side='left')

    game = card('Game network', 'Export a new env.txt for a supported game runtime. LAN accepts optional private IPv4 peers separated by commas. Internet allows external servers. Sign-in and matchmaking depend on the game and service.')
    bar = row(game)
    mode = ttk.Combobox(bar, values=('Off', 'LAN', 'Internet'), width=11, state='readonly')
    mode.current(0)
    mode.pack(side='left', padx=(0, 8))
    peers = entry(bar, '', 25)
    def save():
        chosen = ('off', 'lan', 'online')[mode.current()]
        if chosen == 'online' and not messagebox.askyesno('Allow Internet access?', 'This lets the game use external IPv4 sockets and DNS. Only continue for a trusted game.'):
            return
        source = filedialog.askdirectory(title='Select the engine source used for this game')
        if not source:
            return
        folder = filedialog.askdirectory(title='Select the game settings folder for a new env.txt')
        if not folder:
            return
        try:
            path = export_game_network(source, Path(folder)/'env.txt', chosen, peers.get())
            ui.write(f'Saved {path}. Restart the game to apply its network mode.', 'ok')
        except (ValueError, OSError) as error:
            messagebox.showerror('Network settings', str(error))
    ui.button(bar, 'Export env.txt', save).pack(side='left')


def stop(ui):
    if ui.companion:
        ui.companion.stop()
        ui.companion = None
        if ui.page == 'Network':
            ui.show('Network')


def phone_request(ui, host):
    if host is not ui.companion or not host.active() or host.state != 'awaiting':
        return
    if ui.running:
        host.set_state('working')
        return
    source = ui.vars['Executable'].get()
    if not source or sys.platform not in ('win32', 'darwin'):
        host.set_state("declined")
        ui.write('Mobile request declined. Select a game on Windows or macOS first.')
        return
    try:
        target = ui.mac_target.get() if sys.platform == 'darwin' and hasattr(ui, 'mac_target') else (
            'mac-app' if sys.platform == 'darwin' else 'iOS')
        if not messagebox.askyesno('Mobile build request', f'Build {source} for {target} using the current Studio options? Files stay here.'):
            return
        if host is not ui.companion or not host.active() or ui.running:
            return
        ui.show('Build')
        if sys.platform == 'darwin':
            ui.start_mac077()
        else:
            ui.start_next_windows()
    finally:
        if not ui.running:
            host.set_state('declined')
