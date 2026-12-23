// mach3_python_bridge.cpp
// Mach3 plugin to allow Python to interact with Mach3 via TCP socket
//
// This is a minimal proof-of-concept. It opens a TCP server on localhost:5000
// and allows Python to send commands like GET_DRO <n>, SET_DRO <n> <val>, CODE <gcode>, etc.
//
// To build: Add this file to a new DLL project, link with MachIncludes and Winsock2

#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <thread>
#include <atomic>
#include <string>
#include <fstream>
#include <sstream>
#include <iomanip>
#include <vector>
#include <utility>
#include <iostream>
#include <cmath>

#pragma comment(lib, "ws2_32.lib")

// Mach3 callback types (from Blank Plugin)
typedef void (_cdecl *OneShort) ( short );
typedef double (_cdecl *DoubleShort) ( short );
typedef void (_cdecl *VoidShortDouble) ( short , double );
typedef bool (_cdecl *BoolShort) ( short );
typedef void (_cdecl *VoidShortBool) ( short, bool );
typedef void (_cdecl *VoidLPCSTR) (LPCTSTR );
typedef int  (_cdecl *IntShort) ( short );
typedef double (_cdecl *DoubleLPCSTR) (LPCTSTR);
typedef void (_cdecl *VoidLPCSTRDouble) (LPCTSTR, double);
typedef void (_cdecl *VoidShortShortDouble)(short, short, double);
typedef void (_cdecl *VoidVoid)();
typedef void (_cdecl *VoidDouble)(double);
typedef double (_cdecl *DoubleVoid)();
typedef void (_cdecl *VoidShort)(short);
typedef short (_cdecl *ShortVoid)();
typedef double (_cdecl *DoubleShort)(short);
typedef void (_cdecl *VoidShortDouble)(short, double);
typedef short (_cdecl *ShortShort)(short);
typedef void (_cdecl *VoidShortShort)(short, short);

// Mach3 callback pointers (set by Mach3)
static OneShort DoButton = nullptr;
static DoubleShort GetDRO = nullptr;
static VoidShortDouble SetDRO = nullptr;
static BoolShort GetLED = nullptr;
static VoidShortBool SetLED = nullptr;
static VoidLPCSTR Code = nullptr;
static IntShort GetMenuRange = nullptr;
static DoubleLPCSTR GetParam = nullptr;
static VoidLPCSTRDouble SetParam = nullptr;
static VoidShortShortDouble JogOnCB = nullptr;
static VoidShort JogOffCB = nullptr;
static VoidShort HomeCB = nullptr;
static VoidVoid ProbeCB = nullptr;
static VoidVoid DoSpinCWCB = nullptr;
static VoidVoid DoSpinCCWCB = nullptr;
static VoidVoid DoSpinStopCB = nullptr;
static VoidDouble SetSpinSpeedCB = nullptr;
static DoubleVoid GetRPMCB = nullptr;
static VoidShort SetCurrentToolCB = nullptr;
static ShortVoid GetSelectedToolCB = nullptr;
static DoubleShort GetUserDROCB = nullptr;
static VoidShortDouble SetUserDROCB = nullptr;
static ShortShort GetUserLEDCB = nullptr;
static VoidShortShort SetUserLEDCB = nullptr;
static ShortShort GetInputCB = nullptr;
static VoidShortShort SetOutputCB = nullptr;
static unsigned short (_cdecl *IsMovingCB)() = nullptr;
static ShortVoid IsStoppedCB = nullptr;
static VoidLPCSTR MessageCB = nullptr;

// TCP server state
static std::thread server_thread;
static std::atomic<bool> server_running{false};

// Helper: split string by space
auto split(const std::string& s) -> std::vector<std::string> {
    std::istringstream iss(s);
    std::vector<std::string> v;
    std::string part;
    while (iss >> part) v.push_back(part);
    return v;
}

// Motion detection from the machine-coordinate DROs (83/84/85). Sampled by the
// server loop, so the answer does not depend on how often a client asks.
// Only the server thread touches this state.
static double ref_pos[3] = {0, 0, 0};
static bool have_ref = false;
static ULONGLONG last_moved = 0;
static const ULONGLONG MOTION_WINDOW_MS = 300;

static void sample_motion() {
    if (!GetDRO) return;
    double now_pos[3] = { GetDRO(83), GetDRO(84), GetDRO(85) };
    bool changed = false;
    for (int i = 0; i < 3; i++) {
        if (std::abs(now_pos[i] - ref_pos[i]) > 0.0001) changed = true;
    }
    if (have_ref && !changed) return;
    if (have_ref) last_moved = GetTickCount64();
    for (int i = 0; i < 3; i++) ref_pos[i] = now_pos[i];
    have_ref = true;
}

// Mach3's "Machine Is Moving" LED (999), backed up by the X/Y/Z position watch
// in case the LED does not light. Either one saying "moving" wins.
static bool is_moving() {
    sample_motion();
    if (GetLED && GetLED(999)) return true;
    return last_moved != 0 && GetTickCount64() - last_moved < MOTION_WINDOW_MS;
}

// Command handler
auto handle_command(const std::string& cmd) -> std::string {
    auto parts = split(cmd);
    if (parts.empty()) return "ERR Empty command\n";
    
    // GET_DRO command
    if (parts[0] == "GET_DRO" && parts.size() == 2 && GetDRO) {
        int n = std::stoi(parts[1]);
        double val = GetDRO((short)n);
        return "DRO " + std::to_string(n) + " " + std::to_string(val) + "\n";
    }
    
    // SET_DRO command
    if (parts[0] == "SET_DRO" && parts.size() == 3 && SetDRO) {
        int n = std::stoi(parts[1]);
        double val = std::stod(parts[2]);
        SetDRO((short)n, val);
        return "OK\n";
    }
    
    // DO_BUTTON command
    if (parts[0] == "DO_BUTTON" && parts.size() == 2 && DoButton) {
        int n = std::stoi(parts[1]);
        DoButton((short)n);
        return "OK\n";
    }
    
    // OEM_BUTTON command (alias for DO_BUTTON)
    if (parts[0] == "OEM_BUTTON" && parts.size() == 2 && DoButton) {
        int n = std::stoi(parts[1]);
        DoButton((short)n);
        return "OK\n";
    }
    
    // GET_LED command
    if (parts[0] == "GET_LED" && parts.size() == 2 && GetLED) {
        int n = std::stoi(parts[1]);
        bool val = GetLED((short)n);
        return std::string("LED ") + parts[1] + " " + (val ? "1" : "0") + "\n";
    }
    
    // SET_LED command
    if (parts[0] == "SET_LED" && parts.size() == 3 && SetLED) {
        int n = std::stoi(parts[1]);
        bool val = (parts[2] == "1");
        SetLED((short)n, val);
        return "OK\n";
    }
    
    // CODE command
    if (parts[0] == "CODE" && parts.size() >= 2 && Code) {
        std::string gcode = cmd.substr(5); // everything after 'CODE '
        Code(gcode.c_str());
        return "OK\n";
    }
    
    // MULTI_CODE command - handles multi-line G-code
    if (parts[0] == "MULTI_CODE" && parts.size() >= 2 && Code) {
        std::string gcode = cmd.substr(11); // everything after 'MULTI_CODE '
        
        // Split by newlines and send each line separately
        std::istringstream iss(gcode);
        std::string line;
        int line_count = 0;
        
        while (std::getline(iss, line)) {
            // Trim whitespace
            line.erase(0, line.find_first_not_of(" \t\r\n"));
            line.erase(line.find_last_not_of(" \t\r\n") + 1);
            
            // Skip empty lines
            if (line.empty()) continue;
            
            // Send the line to Mach3
            Code(line.c_str());
            line_count++;
        }
        
        std::ostringstream oss;
        oss << "OK " << line_count << " lines sent\n";
        return oss.str();
    }
    
    // LOAD_TO_FILE command - creates a temporary G-code file and loads it into Mach3
    if (parts[0] == "LOAD_TO_FILE" && parts.size() >= 2 && Code) {
        std::string gcode = cmd.substr(13); // everything after 'LOAD_TO_FILE '
        
        // Create a temporary file in Mach3's program directory
        std::string temp_file = "temp_gcode.nc";
        
        // Write the G-code to the file
        std::ofstream file(temp_file);
        if (!file.is_open()) {
            return "ERR Could not create temporary file\n";
        }
        
        file << gcode;
        file.close();
        
        // Send the file load command to Mach3
        std::string load_cmd = "O" + temp_file;
        Code(load_cmd.c_str());
        
        return "OK File loaded: " + temp_file + "\n";
    }
    

    
    // MOVE_ABS command
    if (parts[0] == "MOVE_ABS" && parts.size() >= 3 && Code) {
        // Accepts: MOVE_ABS X 10 Y 20 Z 30 ...
        if ((parts.size() - 1) % 2 != 0) {
            return "ERR Malformed MOVE_ABS command\n";
        }
        std::ostringstream oss;
        // G90 so the target is absolute even if Mach3 was left in G91.
        // Fixed notation: the default keeps only 6 significant digits.
        oss << std::fixed << std::setprecision(6) << "G90 G0";
        for (size_t i = 1; i < parts.size(); i += 2) {
            std::string axis = parts[i];
            double pos = 0.0;
            try {
                pos = std::stod(parts[i + 1]);
            } catch (...) {
                return "ERR Invalid position\n";
            }
            // Only allow valid axis letters
            if (axis != "X" && axis != "Y" && axis != "Z" && axis != "A" && axis != "B" && axis != "C") {
                return "ERR Invalid axis\n";
            }
            oss << " " << axis << pos;
        }
        Code(oss.str().c_str());
        return "OK\n";
    }
    
    // GET_MENU_RANGE command
    if (parts[0] == "GET_MENU_RANGE" && parts.size() == 2 && GetMenuRange) {
        int n = std::stoi(parts[1]);
        int val = GetMenuRange((short)n);
        return "MENU_RANGE " + std::to_string(n) + " " + std::to_string(val) + "\n";
    }
    
    // GET_PARAM command
    if (parts[0] == "GET_PARAM" && parts.size() == 2 && GetParam) {
        const char* param = parts[1].c_str();
        double val = GetParam(param);
        std::ostringstream oss;
        oss << "PARAM " << parts[1] << " " << val << "\n";
        return oss.str();
    }
    
    // SET_PARAM command
    if (parts[0] == "SET_PARAM" && parts.size() == 3 && SetParam) {
        const char* param = parts[1].c_str();
        double val = 0.0;
        try {
            val = std::stod(parts[2]);
        } catch (...) {
            return "ERR Invalid value\n";
        }
        SetParam(param, val);
        return "OK\n";
    }
    
    // JOG_ON command
    if (parts[0] == "JOG_ON" && parts.size() == 4 && JogOnCB) {
        short axis = (short)toupper(parts[1][0]) - 'X';
        short dir = (short)std::stoi(parts[2]);
        double speed = std::stod(parts[3]);
        JogOnCB(axis, dir, speed);
        return "OK\n";
    }
    
    // JOG_OFF command
    if (parts[0] == "JOG_OFF" && parts.size() == 2 && JogOffCB) {
        short axis = (short)toupper(parts[1][0]) - 'X';
        JogOffCB(axis);
        return "OK\n";
    }
    
    // HOME command
    if (parts[0] == "HOME" && parts.size() == 2 && HomeCB) {
        short axis = (short)toupper(parts[1][0]) - 'X';
        HomeCB(axis);
        return "OK\n";
    }
    
    // PROBE command
    if (parts[0] == "PROBE" && ProbeCB) {
        ProbeCB();
        return "OK\n";
    }
    
    // SPINDLE_ON command
    if (parts[0] == "SPINDLE_ON" && DoSpinCWCB) {
        DoSpinCWCB();
        return "OK\n";
    }
    
    // SPINDLE_OFF command
    if (parts[0] == "SPINDLE_OFF" && DoSpinStopCB) {
        DoSpinStopCB();
        return "OK\n";
    }
    
    // SET_SPINDLE_SPEED command
    if (parts[0] == "SET_SPINDLE_SPEED" && parts.size() == 2 && SetSpinSpeedCB) {
        double rpm = std::stod(parts[1]);
        SetSpinSpeedCB(rpm);
        return "OK\n";
    }
    
    // GET_SPINDLE_SPEED command
    if (parts[0] == "GET_SPINDLE_SPEED" && GetRPMCB) {
        double rpm = GetRPMCB();
        std::ostringstream oss;
        oss << "SPINDLE_SPEED " << rpm << "\n";
        return oss.str();
    }
    
    // SET_TOOL command
    if (parts[0] == "SET_TOOL" && parts.size() == 2 && SetCurrentToolCB) {
        short tool = (short)std::stoi(parts[1]);
        SetCurrentToolCB(tool);
        return "OK\n";
    }
    
    // GET_TOOL command
    if (parts[0] == "GET_TOOL" && GetSelectedToolCB) {
        short tool = GetSelectedToolCB();
        std::ostringstream oss;
        oss << "TOOL " << tool << "\n";
        return oss.str();
    }
    
    // CYCLE_START command
    if (parts[0] == "CYCLE_START" && DoButton) {
        DoButton(1000); // OEM Cycle Start
        return "OK\n";
    }
    
    // FEED_HOLD command
    if (parts[0] == "FEED_HOLD" && DoButton) {
        DoButton(1001); // OEM Feed Hold
        return "OK\n";
    }
    
    // STOP command
    if (parts[0] == "STOP" && DoButton) {
        DoButton(1003); // OEM Stop (screen code 2 is Rewind, not Stop)
        return "OK\n";
    }
    
    // GET_USER_DRO command
    if (parts[0] == "GET_USER_DRO" && parts.size() == 2 && GetUserDROCB) {
        short n = (short)std::stoi(parts[1]);
        double val = GetUserDROCB(n);
        std::ostringstream oss;
        oss << "USER_DRO " << n << " " << val << "\n";
        return oss.str();
    }
    
    // SET_USER_DRO command
    if (parts[0] == "SET_USER_DRO" && parts.size() == 3 && SetUserDROCB) {
        short n = (short)std::stoi(parts[1]);
        double val = std::stod(parts[2]);
        SetUserDROCB(n, val);
        return "OK\n";
    }
    
    // GET_USER_LED command
    if (parts[0] == "GET_USER_LED" && parts.size() == 2 && GetUserLEDCB) {
        short n = (short)std::stoi(parts[1]);
        short val = GetUserLEDCB(n);
        std::ostringstream oss;
        oss << "USER_LED " << n << " " << val << "\n";
        return oss.str();
    }
    
    // SET_USER_LED command
    if (parts[0] == "SET_USER_LED" && parts.size() == 3 && SetUserLEDCB) {
        short n = (short)std::stoi(parts[1]);
        short val = (short)std::stoi(parts[2]);
        SetUserLEDCB(n, val);
        return "OK\n";
    }
    
    // GET_INPUT command
    if (parts[0] == "GET_INPUT" && parts.size() == 2 && GetInputCB) {
        short n = (short)std::stoi(parts[1]);
        short val = GetInputCB(n);
        std::ostringstream oss;
        oss << "INPUT " << n << " " << val << "\n";
        return oss.str();
    }
    
    // SET_OUTPUT command
    if (parts[0] == "SET_OUTPUT" && parts.size() == 3 && SetOutputCB) {
        short n = (short)std::stoi(parts[1]);
        short val = (short)std::stoi(parts[2]);
        SetOutputCB(n, val);
        return "OK\n";
    }
    
    // ISMOVING command (IS_MOVING accepted as an alias)
    if (parts[0] == "ISMOVING" || parts[0] == "IS_MOVING") {
        bool moving = IsMovingCB ? (IsMovingCB() != 0) : is_moving();
        return std::string("MOVING ") + (moving ? "1\n" : "0\n");
    }

    // IS_STOPPED command
    if (parts[0] == "IS_STOPPED") {
        bool stopped = IsStoppedCB ? (IsStoppedCB() != 0) : !is_moving();
        return std::string("IS_STOPPED ") + (stopped ? "1\n" : "0\n");
    }

    // STATUS command - machine state in one reply, as name=value pairs
    if (parts[0] == "STATUS") {
        if (!GetDRO || !GetLED) {
            return "ERR Status not available\n";
        }
        std::ostringstream oss;
        oss << std::fixed << std::setprecision(6) << "STATUS moving=" << (is_moving() ? 1 : 0);
        const std::pair<const char*, short> leds[] = {
            {"estop", 800}, {"running", 804}, {"spindle_on", 11},
            {"homed_x", 807}, {"homed_y", 808}, {"homed_z", 809},
            {"homed_a", 810}, {"homed_b", 811}, {"homed_c", 812},
            {"tool_change", 806}, {"inch", 801} };
        for (const auto& led : leds) {
            oss << " " << led.first << "=" << (GetLED(led.second) ? 1 : 0);
            // Feed Hold lights LED 80 at once; LED 805 follows later.
            if (led.second == 804) oss << " paused=" << (GetLED(80) || GetLED(805) ? 1 : 0);
        }
        const std::pair<const char*, short> dros[] = {
            {"x", 800}, {"y", 801}, {"z", 802},
            {"machine_x", 83}, {"machine_y", 84}, {"machine_z", 85},
            {"line", 816}, {"feedrate", 818}, {"feed_override", 821},
            {"tool", 824}, {"spindle_rpm", 817}, {"work_offset", 46} };
        for (const auto& dro : dros) oss << " " << dro.first << "=" << GetDRO(dro.second);
        oss << "\n";
        return oss.str();
    }

    // CHECK_MOVEMENT command - movement flag plus current machine position
    if (parts[0] == "CHECK_MOVEMENT") {
        if (!GetDRO) {
            return "ERR DRO not available\n";
        }
        bool moving = is_moving();
        std::ostringstream oss;
        oss << std::fixed << std::setprecision(6) << "MOVEMENT " << (moving ? "1" : "0") << " X" << GetDRO(83)
            << " Y" << GetDRO(84) << " Z" << GetDRO(85) << "\n";
        return oss.str();
    }

    // SHOW_MESSAGE command
    if (parts[0] == "SHOW_MESSAGE" && parts.size() >= 2 && MessageCB) {
        std::string msg = cmd.substr(13); // everything after 'SHOW_MESSAGE '
        MessageCB(msg.c_str());
        return "OK\n";
    }
    
    return "ERR Unknown or malformed command\n";
}

// A bad number (e.g. "GET_DRO abc") makes std::stoi throw. Uncaught on this
// thread that would terminate Mach3, so turn it into an error reply.
static std::string safe_handle(const std::string& cmd) {
    try {
        return handle_command(cmd);
    } catch (...) {
        return "ERR Bad argument\n";
    }
}

static bool readable(SOCKET s, long timeout_us) {
    fd_set set;
    FD_ZERO(&set);
    FD_SET(s, &set);
    timeval tv = { 0, timeout_us };
    return select(0, &set, nullptr, nullptr, &tv) > 0;
}

// Read one request. A request ends at a newline with nothing else following, or
// after a short quiet period (some clients send no newline).
// Returns false when the client should be dropped.
static bool read_command(SOCKET client, std::string& out) {
    const size_t MAX_REQUEST = 65536;
    char buf[4096];
    out.clear();
    do {
        int len = recv(client, buf, sizeof(buf), 0);
        if (len <= 0) return false;
        out.append(buf, len);
        if (out.size() > MAX_REQUEST) return false;
    } while (readable(client, out.back() == '\n' ? 0 : 20000));
    out.erase(out.find_last_not_of("\r\n") + 1);
    return true;
}

// A web page can POST to localhost; never treat HTTP traffic as commands.
static bool looks_like_http(const std::string& s) {
    for (const char* prefix : { "GET /", "POST ", "PUT ", "HEAD ", "OPTIONS " }) {
        if (s.rfind(prefix, 0) == 0) return true;
    }
    return false;
}

// TCP server loop. One thread serves every client with select(), so commands
// never run concurrently, a client that stays connected does not block others,
// and StopPlug() is noticed within 50 ms.
void server_main() {
    WSADATA wsaData;
    if (WSAStartup(MAKEWORD(2,2), &wsaData) != 0) return;
    SOCKET listen_sock = socket(AF_INET, SOCK_STREAM, 0);
    sockaddr_in addr = {};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    addr.sin_port = htons(5000);
    if (bind(listen_sock, (sockaddr*)&addr, sizeof(addr)) != 0 || listen(listen_sock, 8) != 0) {
        closesocket(listen_sock);
        WSACleanup();
        return;
    }

    std::vector<SOCKET> clients;
    while (server_running) {
        fd_set ready;
        FD_ZERO(&ready);
        FD_SET(listen_sock, &ready);
        for (SOCKET c : clients) FD_SET(c, &ready);
        timeval tv = { 0, 50000 };
        if (select(0, &ready, nullptr, nullptr, &tv) == SOCKET_ERROR) break;
        sample_motion();

        if (FD_ISSET(listen_sock, &ready)) {
            SOCKET client = accept(listen_sock, nullptr, nullptr);
            if (client != INVALID_SOCKET) {
                if (clients.size() < FD_SETSIZE - 1) clients.push_back(client);
                else closesocket(client);
            }
        }

        for (size_t i = 0; i < clients.size() && server_running; ) {
            SOCKET client = clients[i];
            if (!FD_ISSET(client, &ready)) { i++; continue; }
            std::string command;
            if (read_command(client, command) && !looks_like_http(command)) {
                std::string resp = safe_handle(command);
                send(client, resp.c_str(), (int)resp.size(), 0);
                i++;
            } else {
                closesocket(client);
                clients.erase(clients.begin() + i);
            }
        }
    }
    for (SOCKET c : clients) closesocket(c);
    closesocket(listen_sock);
    WSACleanup();
}

// Plugin entry points (called by Mach3)
extern "C" __declspec(dllexport) void SetDoButton(OneShort p) { DoButton = p; }
extern "C" __declspec(dllexport) void SetGetDRO(DoubleShort p) { GetDRO = p; }
extern "C" __declspec(dllexport) void SetSetDRO(VoidShortDouble p) { SetDRO = p; }
extern "C" __declspec(dllexport) void SetGetLED(BoolShort p) { GetLED = p; }
extern "C" __declspec(dllexport) void SetSetLED(VoidShortBool p) { SetLED = p; }
extern "C" __declspec(dllexport) void SetCode(VoidLPCSTR p) { Code = p; }
extern "C" __declspec(dllexport) void SetGetMenuRange(IntShort p) { GetMenuRange = p; }
extern "C" __declspec(dllexport) void SetGetParam(DoubleLPCSTR p) { GetParam = p; }
extern "C" __declspec(dllexport) void SetSetParam(VoidLPCSTRDouble p) { SetParam = p; }
extern "C" __declspec(dllexport) void SetJogOn(VoidShortShortDouble p) { JogOnCB = p; }
extern "C" __declspec(dllexport) void SetJogOff(VoidShort p) { JogOffCB = p; }
extern "C" __declspec(dllexport) void SetHome(VoidShort p) { HomeCB = p; }
extern "C" __declspec(dllexport) void SetProbe(VoidVoid p) { ProbeCB = p; }
extern "C" __declspec(dllexport) void SetDoSpinCW(VoidVoid p) { DoSpinCWCB = p; }
extern "C" __declspec(dllexport) void SetDoSpinCCW(VoidVoid p) { DoSpinCCWCB = p; }
extern "C" __declspec(dllexport) void SetDoSpinStop(VoidVoid p) { DoSpinStopCB = p; }
extern "C" __declspec(dllexport) void SetSetSpinSpeed(VoidDouble p) { SetSpinSpeedCB = p; }
extern "C" __declspec(dllexport) void SetGetRPM(DoubleVoid p) { GetRPMCB = p; }
extern "C" __declspec(dllexport) void SetSetCurrentTool(VoidShort p) { SetCurrentToolCB = p; }
extern "C" __declspec(dllexport) void SetGetSelectedTool(ShortVoid p) { GetSelectedToolCB = p; }
extern "C" __declspec(dllexport) void SetGetUserDRO(DoubleShort p) { GetUserDROCB = p; }
extern "C" __declspec(dllexport) void SetSetUserDRO(VoidShortDouble p) { SetUserDROCB = p; }
extern "C" __declspec(dllexport) void SetGetUserLED(ShortShort p) { GetUserLEDCB = p; }
extern "C" __declspec(dllexport) void SetSetUserLED(VoidShortShort p) { SetUserLEDCB = p; }
extern "C" __declspec(dllexport) void SetGetInput(ShortShort p) { GetInputCB = p; }
extern "C" __declspec(dllexport) void SetSetOutput(VoidShortShort p) { SetOutputCB = p; }
extern "C" __declspec(dllexport) void SetIsMoving(unsigned short (_cdecl *p)()) { IsMovingCB = p; }
extern "C" __declspec(dllexport) void SetIsStopped(ShortVoid p) { IsStoppedCB = p; }
extern "C" __declspec(dllexport) void SetMessage(VoidLPCSTR p) { MessageCB = p; }

// Plugin name function - returns the name that appears in Mach3's plugin list
extern "C" __declspec(dllexport) char* SetProName(const char* name) {
    // Return a static string that will be displayed in Mach3's plugin list
    static char name_buffer[256];
    strcpy_s(name_buffer, sizeof(name_buffer), "Mach3 Python Bridge v1.0");
    return name_buffer;
}

// Critical function that Mach3 calls to initialize the plugin
extern "C" __declspec(dllexport) bool InitControl(void* oEngine, void* oSetup, void* oMainPlanner, void* oView) {
    // Callback wiring must be done by Mach3 or the host plugin using the Set... functions.
    return true;
}

// Called by Mach3 when plugin is loaded
extern "C" __declspec(dllexport) void PostInitControl() {
    if (!server_thread.joinable()) {
        server_running = true; // set before the thread starts so StopPlug cannot be overwritten
        server_thread = std::thread(server_main);
    }
}

// Called by Mach3 when plugin is unloaded
extern "C" __declspec(dllexport) void StopPlug() {
    server_running = false;
    if (server_thread.joinable()) {
        server_thread.join();
    }
}

// Required plugin exports (minimal stubs)
extern "C" __declspec(dllexport) void Update() {}
extern "C" __declspec(dllexport) void Config() {}
extern "C" __declspec(dllexport) void Reset() {}
extern "C" __declspec(dllexport) void Home(short) {}
extern "C" __declspec(dllexport) void Probe() {}
extern "C" __declspec(dllexport) void JogOn(short, short, double) {}
extern "C" __declspec(dllexport) void JogOff(short) {}
extern "C" __declspec(dllexport) void Purge(short) {}

// Additional required exports
extern "C" __declspec(dllexport) void DoDwell(double) {} 