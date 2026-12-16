#include "win32.hpp"

static constexpr DWORD cap = 32768;
static wchar_t root[cap], cmd[cap], script[cap], path[cap];

static bool installed(const wchar_t* variable, const wchar_t* relative) {
    DWORD len = GetEnvironmentVariableW(variable, path, cap);
    if (!len || len >= cap || !append(path, cap, relative)) return false;
    DWORD attributes = GetFileAttributesW(path);
    return attributes != 0xffffffff && !(attributes & 0x10);
}

extern "C" void entry() {
    DWORD n = GetModuleFileNameW(nullptr, root, cap);
    if (!n || n >= cap) fail(L"Cannot locate NXFusion installation.");
    while (n && root[n-1] != L'\\') --n;
    if (!n) fail(L"Cannot find installation folder.");
    root[n] = 0;
    if (!append(script, cap, root) || !append(script, cap, L"Start-NXFusion.cmd") ||
        GetFileAttributesW(script) == 0xffffffff)
        fail(L"NXFusion files are missing. Run the NXFusion installer again.");

    // After a successful setup, start directly in the graphical workspace.
    // Keep first-run prompts and nonstandard Python installs on the repair path.
    if (installed(L"LOCALAPPDATA", L"\\NXFusionVisualStudio\\studio-requirements.sha256") &&
        (installed(L"LOCALAPPDATA", L"\\Programs\\Python\\Python312\\pythonw.exe") ||
         installed(L"ProgramFiles", L"\\Python312\\pythonw.exe"))) {
        if (ShellExecuteW(nullptr, L"open", path, L"-I bootstrap.py --window", root, 1) > 32)
            ExitProcess(0);
    }
    DWORD m = GetSystemDirectoryW(cmd, cap);
    if (!m || m >= cap || !append(cmd, cap, L"\\cmd.exe"))
        fail(L"Cannot locate Windows command processor.");
    if (ShellExecuteW(nullptr, L"open", cmd, L"/d /c Start-NXFusion.cmd", root, 1) <= 32)
        fail(L"Could not start NXFusion.");
    ExitProcess(0);
}
