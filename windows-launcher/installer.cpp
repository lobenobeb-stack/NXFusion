#include "win32.hpp"
static wchar_t tmp[260],payload[260],ps[32768];
static STARTUPINFOW si;static PROCESS_INFORMATION pi;
// The only child command is fixed. The unique payload path is passed in the inherited environment.
// Install per-user, never overwrite or delete an existing installation; use a new version folder if needed.
static wchar_t command[]=L"powershell.exe -NoProfile -Command \"$ErrorActionPreference='Stop'; try { Add-Type -AssemblyName System.IO.Compression.FileSystem; $base=Join-Path $env:LOCALAPPDATA 'NXFusion'; [void][IO.Directory]::CreateDirectory($base); $dest=Join-Path $base 'Studio-" NXFUSION_VERSION L"'; if(Test-Path -LiteralPath $dest){$dest=Join-Path $base ('Studio-" NXFUSION_VERSION L"-'+[Guid]::NewGuid().ToString('N'))}; [void][IO.Directory]::CreateDirectory($dest); [IO.Compression.ZipFile]::ExtractToDirectory($env:NXFUSION_INSTALL_PAYLOAD,$dest); $exe=Join-Path $dest 'NXFusion.exe'; if(!(Test-Path -LiteralPath $exe -PathType Leaf)){throw 'Launcher missing'}; $desktop=[Environment]::GetFolderPath('DesktopDirectory'); $shortcut=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'NXFusion.lnk')); $shortcut.TargetPath=$exe; $shortcut.WorkingDirectory=$dest; $shortcut.IconLocation=$exe+',0'; $shortcut.Save(); Write-Host ('Installed: '+$dest); Start-Process -FilePath $exe; exit 0 } catch { Write-Host $_ -ForegroundColor Red; Read-Host 'Press Enter to close'; exit 1 }\"";
extern "C" void entry(){
    if(MessageBoxW(nullptr,L"Install NXFusion Studio " NXFUSION_VERSION L" for this Windows user and create a desktop icon? On first launch, missing Python and Git can be installed with your approval. Apple developer tools must be supplied separately.",L"NXFusion Setup",0x24)!=6)ExitProcess(0);
    HRSRC r=FindResourceW(nullptr,(const wchar_t*)101,(const wchar_t*)10);if(!r)fail(L"Installer payload is missing.");
    DWORD size=SizeofResource(nullptr,r);HGLOBAL h=LoadResource(nullptr,r);void* data=h?LockResource(h):nullptr;if(!size||!data)fail(L"Installer payload is unreadable.");
    DWORD n=GetTempPathW(260,tmp);if(!n||n>=260||!GetTempFileNameW(tmp,L"NXF",0,payload))fail(L"Cannot create temporary archive.");
    HANDLE f=CreateFileW(payload,0x40000000,0,nullptr,5,0x80,nullptr);if(f==(HANDLE)-1){DeleteFileW(payload);fail(L"Cannot open temporary archive.");}
    DWORD wrote=0;BOOL ok=WriteFile(f,data,size,&wrote,nullptr);CloseHandle(f);if(!ok||wrote!=size){DeleteFileW(payload);fail(L"Cannot write temporary archive.");}
    n=GetSystemDirectoryW(ps,32768);if(!n||n>=32768||!append(ps,32768,L"\\WindowsPowerShell\\v1.0\\powershell.exe")||!SetEnvironmentVariableW(L"NXFUSION_INSTALL_PAYLOAD",payload)){DeleteFileW(payload);fail(L"Cannot prepare installer.");}
    si.cb=sizeof(si);if(!CreateProcessW(ps,command,nullptr,nullptr,0,0,nullptr,nullptr,&si,&pi)){DeleteFileW(payload);fail(L"Cannot start installer.");}
    CloseHandle(pi.thread);WaitForSingleObject(pi.process,0xffffffff);DWORD result=1;GetExitCodeProcess(pi.process,&result);CloseHandle(pi.process);DeleteFileW(payload);if(result)fail(L"Installation failed. See the installer console for details.");ExitProcess(0);
}
