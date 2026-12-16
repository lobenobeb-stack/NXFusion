import AppKit
import Foundation

// Native launcher for the existing NXFusion Studio. Python and Apple tools are
// installed separately; this launcher does not download or run remote scripts.
final class Launcher: NSObject, NSApplicationDelegate {
    private var child: Process?
    private var logFile: FileHandle?
    private var logURL: URL?
    func applicationDidFinishLaunching(_ notification: Notification) {
        guard let root = Bundle.main.resourceURL?.appendingPathComponent("Studio"),
              FileManager.default.fileExists(atPath: root.appendingPathComponent("bootstrap.py").path) else {
            fail("The NXFusion Studio payload is missing. Re-extract the official package.")
            return
        }
        let candidates = ["/opt/homebrew/bin/python3.12", "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12", "/usr/local/bin/python3.12"]
        guard let python = candidates.first(where: readyPython) else {
            let alert = NSAlert()
            alert.messageText = "Python 3.12 with Tcl/Tk is required"
            alert.informativeText = "Install the universal Python 3.12 package, or Homebrew python@3.12 and python-tk@3.12, then reopen NXFusion."
            alert.addButton(withTitle: "Python downloads")
            alert.addButton(withTitle: "Close")
            NSApp.activate(ignoringOtherApps: true)
            if alert.runModal() == .alertFirstButtonReturn, let url = URL(string: "https://www.python.org/downloads/macos/") { NSWorkspace.shared.open(url) }
            NSApp.terminate(nil)
            return
        }
        do {
            let directory = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Logs/NXFusion", isDirectory: true)
            try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
            let url = directory.appendingPathComponent("launcher-\(UUID().uuidString).log")
            guard FileManager.default.createFile(atPath: url.path, contents: nil) else { throw CocoaError(.fileWriteUnknown) }
            let handle = try FileHandle(forWritingTo: url)
            logURL = url; logFile = handle
            let process = Process()
            process.executableURL = URL(fileURLWithPath: python)
            process.arguments = [root.appendingPathComponent("bootstrap.py").path]
            process.currentDirectoryURL = root
            process.standardOutput = handle; process.standardError = handle
            var env = ProcessInfo.processInfo.environment
            env["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + (env["PATH"] ?? "")
            env.removeValue(forKey: "PYTHONHOME"); env.removeValue(forKey: "PYTHONPATH")
            process.environment = env
            process.terminationHandler = { [weak self] process in
                DispatchQueue.main.async {
                    try? self?.logFile?.close()
                    if process.terminationStatus == 0 { NSApp.terminate(nil) }
                    else { self?.fail("Studio exited with code \(process.terminationStatus). Check the setup log.") }
                }
            }
            child = process
            try process.run()
        } catch { fail("NXFusion could not start: \(error.localizedDescription)") }
    }
    private func readyPython(_ path: String) -> Bool {
        guard FileManager.default.isExecutableFile(atPath: path) else { return false }
        let probe = Process()
        probe.executableURL = URL(fileURLWithPath: path)
        #if arch(x86_64)
        let machine = "x86_64"
        #else
        let machine = "arm64"
        #endif
        probe.arguments = ["-I", "-c", "import sys, tkinter, platform; sys.exit(0 if sys.version_info[:2] == (3,12) and platform.machine() == '\(machine)' else 1)"]
        probe.standardOutput = FileHandle.nullDevice; probe.standardError = FileHandle.nullDevice
        do { try probe.run(); probe.waitUntilExit(); return probe.terminationStatus == 0 } catch { return false }
    }
    private func fail(_ message: String) {
        let alert = NSAlert(); alert.alertStyle = .warning
        alert.messageText = "NXFusion could not start"
        alert.informativeText = message
        if logURL != nil { alert.addButton(withTitle: "Open log") }
        alert.addButton(withTitle: "Close")
        NSApp.activate(ignoringOtherApps: true)
        if alert.runModal() == .alertFirstButtonReturn, let url = logURL { NSWorkspace.shared.open(url) }
        NSApp.terminate(nil)
    }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        // Do not kill a Studio or a game build by quitting its wrapper.
        return child?.isRunning == true ? .terminateCancel : .terminateNow
    }
}
let app = NSApplication.shared
let delegate = Launcher()
app.setActivationPolicy(.accessory)
app.delegate = delegate
app.run()
