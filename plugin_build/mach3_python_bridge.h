#include <windows.h>
#pragma once

// Exported functions for Mach3 plugin interface
extern "C" __declspec(dllexport) void SetDoButton(void (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetGetDRO(double (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetSetDRO(void (_cdecl *)(short, double));
extern "C" __declspec(dllexport) void SetGetLED(bool (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetSetLED(void (_cdecl *)(short, bool));
extern "C" __declspec(dllexport) void SetCode(void (_cdecl *)(LPCTSTR));
extern "C" __declspec(dllexport) void SetGetMenuRange(int (_cdecl *)(short));
extern "C" __declspec(dllexport) void PostInitControl();
extern "C" __declspec(dllexport) void StopPlug();
extern "C" __declspec(dllexport) void Update();
extern "C" __declspec(dllexport) void Config();
extern "C" __declspec(dllexport) void Reset();
extern "C" __declspec(dllexport) void Home(short);
extern "C" __declspec(dllexport) void Probe();
extern "C" __declspec(dllexport) void JogOn(short, short, double);
extern "C" __declspec(dllexport) void JogOff(short);
extern "C" __declspec(dllexport) void Purge(short);
extern "C" __declspec(dllexport) void DoDwell(double);
extern "C" __declspec(dllexport) bool InitControl(void*, void*, void*, void*);
extern "C" __declspec(dllexport) char* SetProName(const char*);
extern "C" __declspec(dllexport) void SetGetParam(double (_cdecl *)(LPCTSTR));
extern "C" __declspec(dllexport) void SetSetParam(void (_cdecl *)(LPCTSTR, double));
extern "C" __declspec(dllexport) void SetJogOn(void (_cdecl *)(short, short, double));
extern "C" __declspec(dllexport) void SetJogOff(void (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetHome(void (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetProbe(void (_cdecl *)());
extern "C" __declspec(dllexport) void SetDoSpinCW(void (_cdecl *)());
extern "C" __declspec(dllexport) void SetDoSpinCCW(void (_cdecl *)());
extern "C" __declspec(dllexport) void SetDoSpinStop(void (_cdecl *)());
extern "C" __declspec(dllexport) void SetSetSpinSpeed(void (_cdecl *)(double));
extern "C" __declspec(dllexport) void SetGetRPM(double (_cdecl *)());
extern "C" __declspec(dllexport) void SetSetCurrentTool(void (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetGetSelectedTool(short (_cdecl *)());
extern "C" __declspec(dllexport) void SetGetUserDRO(double (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetSetUserDRO(void (_cdecl *)(short, double));
extern "C" __declspec(dllexport) void SetGetUserLED(short (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetSetUserLED(void (_cdecl *)(short, short));
extern "C" __declspec(dllexport) void SetGetInput(short (_cdecl *)(short));
extern "C" __declspec(dllexport) void SetSetOutput(void (_cdecl *)(short, short));
extern "C" __declspec(dllexport) void SetIsMoving(unsigned short (_cdecl *)());
extern "C" __declspec(dllexport) void SetIsStopped(short (_cdecl *)());
extern "C" __declspec(dllexport) void SetMessage(void (_cdecl *)(LPCTSTR)); 