#include "win32.hpp"
static wchar_t root[32768],cmd[32768],script[32768];
extern "C" void entry(){
    DWORD n=GetModuleFileNameW(nullptr,root,32768);if(!n||n>=32768)fail(L"Cannot locate NXFusion installation.");
    while(n&&root[n-1]!=L'\\')--n;if(!n)fail(L"Cannot find installation folder.");root[n]=0;
    if(!append(script,32768,root)||!append(script,32768,L"Start-NXFusion.cmd")||GetFileAttributesW(script)==0xffffffff)fail(L"NXFusion files are missing. Run the NXFusion installer again.");
    DWORD m=GetSystemDirectoryW(cmd,32768);if(!m||m>=32768||!append(cmd,32768,L"\\cmd.exe"))fail(L"Cannot locate Windows command processor.");
    if(ShellExecuteW(nullptr,L"open",cmd,L"/d /c Start-NXFusion.cmd",root,1)<=32)fail(L"Could not start NXFusion.");ExitProcess(0);
}
