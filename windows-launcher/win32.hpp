#pragma once
// Minimal Win32 ABI declarations, for a freestanding x64 Windows launcher.
using DWORD=unsigned long; using BOOL=int; using HANDLE=void*; using HMODULE=void*; using HRSRC=void*; using HGLOBAL=void*; using HWND=void*; using LONG_PTR=long long;
struct STARTUPINFOW {DWORD cb; wchar_t *reserved,*desktop,*title; DWORD x,y,xsize,ysize,xchars,ychars,fill,flags; unsigned short show,cbReserved; unsigned char* reserved2; HANDLE in,out,err;};
struct PROCESS_INFORMATION {HANDLE process,thread; DWORD processId,threadId;};
extern "C" {
__declspec(dllimport) DWORD __stdcall GetModuleFileNameW(HMODULE,wchar_t*,DWORD);
__declspec(dllimport) DWORD __stdcall GetSystemDirectoryW(wchar_t*,DWORD);
__declspec(dllimport) DWORD __stdcall GetEnvironmentVariableW(const wchar_t*,wchar_t*,DWORD);
__declspec(dllimport) DWORD __stdcall GetFileAttributesW(const wchar_t*);
__declspec(dllimport) void __stdcall ExitProcess(unsigned);
__declspec(dllimport) LONG_PTR __stdcall ShellExecuteW(HWND,const wchar_t*,const wchar_t*,const wchar_t*,const wchar_t*,int);
__declspec(dllimport) int __stdcall MessageBoxW(HWND,const wchar_t*,const wchar_t*,unsigned);
__declspec(dllimport) HRSRC __stdcall FindResourceW(HMODULE,const wchar_t*,const wchar_t*);
__declspec(dllimport) HGLOBAL __stdcall LoadResource(HMODULE,HRSRC);
__declspec(dllimport) DWORD __stdcall SizeofResource(HMODULE,HRSRC);
__declspec(dllimport) void* __stdcall LockResource(HGLOBAL);
__declspec(dllimport) DWORD __stdcall GetTempPathW(DWORD,wchar_t*);
__declspec(dllimport) unsigned __stdcall GetTempFileNameW(const wchar_t*,const wchar_t*,unsigned,wchar_t*);
__declspec(dllimport) HANDLE __stdcall CreateFileW(const wchar_t*,DWORD,DWORD,void*,DWORD,DWORD,HANDLE);
__declspec(dllimport) BOOL __stdcall WriteFile(HANDLE,const void*,DWORD,DWORD*,void*);
__declspec(dllimport) BOOL __stdcall CloseHandle(HANDLE);
__declspec(dllimport) BOOL __stdcall DeleteFileW(const wchar_t*);
__declspec(dllimport) BOOL __stdcall SetEnvironmentVariableW(const wchar_t*,const wchar_t*);
__declspec(dllimport) BOOL __stdcall CreateProcessW(const wchar_t*,wchar_t*,void*,void*,BOOL,DWORD,void*,const wchar_t*,STARTUPINFOW*,PROCESS_INFORMATION*);
__declspec(dllimport) DWORD __stdcall WaitForSingleObject(HANDLE,DWORD);
__declspec(dllimport) BOOL __stdcall GetExitCodeProcess(HANDLE,DWORD*);
}
inline bool append(wchar_t* dst,unsigned cap,const wchar_t* src){unsigned i=0;while(i<cap&&dst[i])++i;while(*src&&i+1<cap)dst[i++]=*src++;if(i>=cap)return false;dst[i]=0;return !*src;}
inline void fail(const wchar_t* msg){MessageBoxW(nullptr,msg,L"NXFusion",0x10);ExitProcess(1);}
