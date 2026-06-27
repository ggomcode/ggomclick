import cv2
import numpy as np
import win32gui
import win32ui
import win32con
import win32api
import time
import random
import os
import ctypes
import glob
import threading
import sys
import winsound
import re
import socket
import json
import urllib.request
import urllib.parse
import tkinter as tk
from tkinter import scrolledtext, messagebox

def get_resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# DPI 인지 설정 (고해상도 모니터 대응)
try:
    ctypes.windll.user32.SetProcessDPIAware()
except:
    pass

# 현재 모니터의 DPI 스케일 계산 및 접미사 설정
DETECTED_SCALING = 1.5
DETECTED_SUFFIX = ""

try:
    # Windows 10 이상 지원 API 시도
    dpi = ctypes.windll.user32.GetDpiForSystem()
    DETECTED_SCALING = dpi / 96.0
except:
    try:
        # 하위 버전 Windows 및 대체 수단 시도
        hdc = ctypes.windll.user32.GetDC(0)
        dpi = ctypes.windll.gdi32.GetDeviceCaps(hdc, 88)  # 88 = LOGPIXELSX
        ctypes.windll.user32.ReleaseDC(0, hdc)
        DETECTED_SCALING = dpi / 96.0
    except:
        DETECTED_SCALING = 1.5  # 감지 실패 시 원본 기준인 1.5 배율로 가정

if DETECTED_SCALING <= 1.1:
    DETECTED_SUFFIX = "_66"
elif DETECTED_SCALING <= 1.35:
    DETECTED_SUFFIX = "_83"
else:
    DETECTED_SUFFIX = ""

# 시스템 절전 모드 진입 방지 (프로그램 실행 중 유지)
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002

def keep_awake():
    """시스템이 절전 모드로 들어가거나 화면이 꺼지는 것을 방지합니다."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED)
    except:
        pass

def allow_sleep():
    """절전 모드 방지를 해제합니다."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
    except:
        pass

def get_target_images():
    images = []
    # 기존 설정 유지 (하위 호환성)
    known_configs = {
        "layer1_target3.png": {"name": "레이어1 타겟3(팝업/확인)", "threshold": 0.85, "method": "auto"},
        "layer1_target5.png": {"name": "레이어1 타겟5(학습하기/다음)", "threshold": 0.80, "method": "auto"},
        "layer1_target6.png": {"name": "모든 강의 종료 안내 화면", "threshold": 0.80, "method": "edge"},
        "layer1_target7.png": {"name": "종료 확인 버튼", "threshold": 0.80, "method": "edge"},
        "layer2_target2.png": {"name": "레이어2 타겟2(OX진입방지/스킵)", "threshold": 0.75, "method": "edge"},
        "layer2_target3.png": {"name": "말풍선 글자(80px 하단 클릭)", "threshold": 0.75, "method": "auto", "click_offset_y": 80},
        "layer2_target4.png": {"name": "말풍선 버튼 통합(45px 하단 클릭)", "threshold": 0.65, "method": "edge", "click_offset_y": 45},
        "layer3_target3.png": {"name": "신규 퀴즈 화면(진입 감지)", "threshold": 0.75, "method": "edge"},
        "layer3_target4.png": {"name": "레이어3 타겟4", "threshold": 0.72, "method": "edge"},
        "layer3_target5.png": {"name": "OX퀴즈 선택지 영역(진입 감지)", "threshold": 0.70, "method": "edge"},
        "layer4_target1.png": {"name": "OX퀴즈 O선택지(오인식 방지)", "threshold": 0.70, "method": "edge"},
        "layer4_target2.png": {"name": "OX퀴즈 X선택지(오인식 방지)", "threshold": 0.70, "method": "edge"},
        "layer4_target3.png": {"name": "선다형 퀴즈 화면(진입 감지)", "threshold": 0.75, "method": "edge"},
        "layer4_target4.png": {"name": "신규 선다형 선택지 4", "threshold": 0.70, "method": "edge"},
        "layer4_target5.png": {"name": "신규 선다형 선택지 5", "threshold": 0.70, "method": "edge"},
        "layer4_target6.png": {"name": "신규 선다형 선택지 6", "threshold": 0.70, "method": "edge"},
        "layer4_target7.png": {"name": "신규 선다형 선택지 7", "threshold": 0.70, "method": "edge"}
    }
    
    # assets 폴더의 모든 png 파일 검색
    assets_dir = get_resource_path("assets")
    all_files = glob.glob(os.path.join(assets_dir, "*.png"))
    
    # 접미사가 없는 오리지널(베이스) 파일 목록만 추출
    base_files = []
    for path in all_files:
        fname = os.path.basename(path)
        if fname.endswith("_66.png") or fname.endswith("_83.png"):
            continue
        base_files.append(path)
    
    # 정렬 기준: 레이어(낮을수록 우선), 타겟 번호(낮을수록 우선)
    def sort_key(path):
        filename = os.path.basename(path)
        # 레이어 추출 (layer2, L2 등)
        layer_match = re.search(r'(?:layer|L)(\d+)', filename, re.IGNORECASE)
        layer = int(layer_match.group(1)) if layer_match else 999
        
        # 타겟 번호 추출 (target1, T1 등)
        target_match = re.search(r'(?:target|T)(\d+)', filename, re.IGNORECASE)
        target = int(target_match.group(1)) if target_match else 999
        
        # 레이어와 타겟 번호 모두 오름차순(+) - 숫자가 작을수록 우선
        return (layer, target, filename)
        
    for path in sorted(base_files, key=sort_key):
        filename = os.path.basename(path)
        
        # 현재 감지된 배율에 대응하는 파일 경로 결정
        name_part, ext = os.path.splitext(filename)
        scaled_filename = f"{name_part}{DETECTED_SUFFIX}{ext}"
        scaled_path = os.path.join(assets_dir, scaled_filename)
        
        # 해당 배율의 파일이 존재하는지 확인하고, 있으면 사용하고 없으면 원본(Fallback) 사용
        final_path = path
        if DETECTED_SUFFIX and os.path.exists(scaled_path):
            final_path = scaled_path
            
        # 이미지 읽기 및 전처리
        img_color = cv2.imread(final_path)
        if img_color is None:
            # 혹시라도 실패 시 오리지널 원본 파일로 재시도
            img_color = cv2.imread(path)
            if img_color is None: continue
        
        img_gray = cv2.cvtColor(img_color, cv2.COLOR_BGR2GRAY)
        img_edge = cv2.Canny(img_gray, 50, 150)
        
        # 엣지 인식률 향상: 팽창(Dilation)을 통해 윤곽선을 약간 두껍게 보강
        kernel = np.ones((2, 2), np.uint8)
        img_edge = cv2.dilate(img_edge, kernel, iterations=1)
        
        # 축소 본 생성 (0.5배) - 고속 스캔용
        small_color = cv2.resize(img_color, (0, 0), fx=0.5, fy=0.5)
        small_edge = cv2.resize(img_edge, (0, 0), fx=0.5, fy=0.5)
        
        method = "auto"
        if "_edge" in filename.lower(): method = "edge"
        elif "_color" in filename.lower(): method = "color"
        threshold = 0.8
        name = filename
        click_offset_y = 0
        
        if filename in known_configs:
            method = known_configs[filename]["method"]
            threshold = known_configs[filename]["threshold"]
            name = known_configs[filename]["name"]
            click_offset_y = known_configs[filename].get("click_offset_y", 0)
            
        images.append({
            "name": name,
            "path": final_path,
            "threshold": threshold,
            "method": method,
            "click_offset_y": click_offset_y,
            "img_color": img_color,
            "img_edge": img_edge,
            "small_color": small_color,
            "small_edge": small_edge
        })
    return images

# --- 설정 ---
TARGET_WINDOW_TITLE = "Microsoft Edge"  # 엣지 브라우저 기준
TARGET_IMAGES = get_target_images()

# 스크롤 설정 (브라우저 절전 방지를 위해 1~2분 주기로 단축)
NEXT_SCROLL_INTERVAL = random.uniform(60, 120)
LAST_SCROLL_TIME = time.time()

def capture_window_color(hwnd):
    """창이 가려져 있어도 해당 창의 내용만 쏙 빼서 캡처합니다 (백그라운드 대응)."""
    try:
        rect = win32gui.GetWindowRect(hwnd)
        w = rect[2] - rect[0]
        h = rect[3] - rect[1]

        hwndDC = win32gui.GetWindowDC(hwnd)
        mfcDC  = win32ui.CreateDCFromHandle(hwndDC)
        saveDC = mfcDC.CreateCompatibleDC()

        saveBitMap = win32ui.CreateBitmap()
        saveBitMap.CreateCompatibleBitmap(mfcDC, w, h)
        saveDC.SelectObject(saveBitMap)
        
        result = ctypes.windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 2)
        if result != 1:
            saveDC.BitBlt((0, 0), (w, h), mfcDC, (0, 0), win32con.SRCCOPY)

        signedIntsArray = saveBitMap.GetBitmapBits(True)
        img = np.frombuffer(signedIntsArray, dtype='uint8')
        img.shape = (h, w, 4)

        win32gui.DeleteObject(saveBitMap.GetHandle())
        saveDC.DeleteDC()
        mfcDC.DeleteDC()
        win32gui.ReleaseDC(hwnd, hwndDC)

        return cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
    except Exception as e:
        return None

def background_click(hwnd, x, y):
    """마우스를 실제로 움직이지 않고 해당 좌표에 즉각적인 클릭 신호를 보냅니다."""
    lParam = win32api.MAKELONG(x, y)
    # WM_MOUSEMOVE를 제거하여 브라우저의 활성화 트리거를 최소화함
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONDOWN, win32con.MK_LBUTTON, lParam)
    time.sleep(random.uniform(0.1, 0.2))
    win32gui.PostMessage(hwnd, win32con.WM_LBUTTONUP, 0, lParam)

def background_scroll(hwnd, target_hwnd=None):
    """무작위로 화면을 아래로 내렸다가 다시 위로 올립니다."""
    rect = win32gui.GetClientRect(hwnd)
    cx = (rect[2] - rect[0]) // 2
    cy = (rect[3] - rect[1]) // 2
    try:
        screen_point = win32gui.ClientToScreen(hwnd, (cx, cy))
        lParam = win32api.MAKELONG(screen_point[0], screen_point[1])
    except:
        return

    if target_hwnd is None:
        target_hwnd = hwnd
        def find_render_widget(child_hwnd, ctx):
            nonlocal target_hwnd
            try:
                if win32gui.GetClassName(child_hwnd) == "Chrome_RenderWidgetHostHWND":
                    if win32gui.IsWindowVisible(child_hwnd):
                        target_hwnd = child_hwnd
                        return False
            except:
                pass
            return True

        try: win32gui.EnumChildWindows(hwnd, find_render_widget, None)
        except: pass

    # 150 ~ 300px 사이의 랜덤 스크롤 양 설정
    total_scroll = random.randint(150, 300)
    steps = random.randint(5, 8)
    delta_per_step = total_scroll // steps

    # 아래로 스크롤
    for _ in range(steps):
        # 방식 1: 표준 휠 메시지
        wParam_wheel = win32api.MAKELONG(0, (-delta_per_step) & 0xFFFF)
        win32gui.PostMessage(target_hwnd, win32con.WM_MOUSEWHEEL, wParam_wheel, lParam)
        # 방식 2: 수직 스크롤 바 직접 조작 신호 (비활성화 시 더 효과적일 수 있음)
        win32gui.PostMessage(target_hwnd, win32con.WM_VSCROLL, win32con.SB_LINEDOWN, 0)
        time.sleep(random.uniform(0.02, 0.05))
        
    time.sleep(random.uniform(1.0, 2.0))
    
    # 위로 스크롤
    for _ in range(steps):
        wParam_wheel = win32api.MAKELONG(0, delta_per_step & 0xFFFF)
        win32gui.PostMessage(target_hwnd, win32con.WM_MOUSEWHEEL, wParam_wheel, lParam)
        win32gui.PostMessage(target_hwnd, win32con.WM_VSCROLL, win32con.SB_LINEUP, 0)
        time.sleep(random.uniform(0.02, 0.05))

    # 추가: 브라우저에 가상의 활동 신호를 보내 활동 중임을 알림 (더 사람처럼 보이게 개선)
    try:
        # 1. 미세한 마우스 이동 신호 (클릭 없이 좌표만 1~2px 랜덤 이동)
        dummy_x = random.randint(0, 10)
        dummy_y = random.randint(0, 10)
        win32gui.PostMessage(target_hwnd, win32con.WM_MOUSEMOVE, 0, win32api.MAKELONG(dummy_x, dummy_y))
        
        # 2. 무작위 기능 키 선택 (Shift, Ctrl, Alt 중 하나)
        stealth_key = random.choice([win32con.VK_SHIFT, win32con.VK_CONTROL, win32con.VK_MENU])
        win32gui.PostMessage(target_hwnd, win32con.WM_KEYDOWN, stealth_key, 0)
        time.sleep(random.uniform(0.05, 0.1))
        win32gui.PostMessage(target_hwnd, win32con.WM_KEYUP, stealth_key, 0)
    except:
        pass


class GgomClickApp:
    def __init__(self, root):
        self.root = root
        self.root.title("꼼클릭 v1.0")
        self.root.geometry("650x500")
        self.root.configure(bg="#f5f6fa")
        
        try:
            self.root.iconbitmap(get_resource_path("icon.ico"))
        except:
            pass
        
        self.target_hwnd = None
        self.is_running = False
        
        # 명령행 인자 분석 (-normal 또는 --normal 옵션)
        self.force_normal_mode = False
        for arg in sys.argv[1:]:
            if arg.lower() in ["-normal", "--normal"]:
                self.force_normal_mode = True
        
        # OX 퀴즈 자동 풀이 상태 기록 변수
        self.ox_history = {
            "last_attempt": None,
            "failed_choice": None,
            "in_ox_quiz": False
        }
        self.ox_absent_ticks = 0
        
        # --- UI 구성 ---
        top_frame = tk.Frame(root, bg="#f5f6fa")
        top_frame.pack(pady=15, fill=tk.X, padx=10)
        
        self.status_lbl = tk.Label(top_frame, text="선택된 창: 없음", font=("맑은 고딕", 11, "bold"), bg="#f5f6fa", fg="#2f3640")
        self.status_lbl.pack(pady=5)
        
        # 1. 브라우저 실행 프레임 (윗쪽 배치)
        browser_frame = tk.Frame(root, bg="#f5f6fa")
        browser_frame.pack(pady=5)
        
        self.btn_chrome = tk.Button(browser_frame, text="정답 스캔용 크롬 실행", font=("맑은 고딕", 11, "bold"), width=20, height=1, relief=tk.FLAT)
        self.btn_chrome.pack(side=tk.LEFT, padx=8)
        
        self.btn_edge = tk.Button(browser_frame, text="정답 스캔용 엣지 실행", font=("맑은 고딕", 11, "bold"), width=20, height=1, relief=tk.FLAT)
        self.btn_edge.pack(side=tk.LEFT, padx=8)
        
        # 2. 제어 컨트롤 프레임 (아랫쪽 배치)
        control_frame = tk.Frame(root, bg="#f5f6fa")
        control_frame.pack(pady=10)
        
        self.btn_select = tk.Button(control_frame, text="1. 타겟 창 선택", font=("맑은 고딕", 11, "bold"), width=15, height=1, relief=tk.FLAT)
        self.btn_select.pack(side=tk.LEFT, padx=6)
        
        self.btn_start = tk.Button(control_frame, text="2. 꼼클릭 시작", font=("맑은 고딕", 11, "bold"), width=15, height=1, relief=tk.FLAT)
        self.btn_start.pack(side=tk.LEFT, padx=6)
        
        self.btn_stop = tk.Button(control_frame, text="3. 중지", font=("맑은 고딕", 11, "bold"), width=10, height=1, relief=tk.FLAT)
        self.btn_stop.pack(side=tk.LEFT, padx=6)
        
        # 버튼 스타일 초기화
        self.enable_btn(self.btn_select, self.start_selection, "#00a8ff")
        self.disable_btn(self.btn_start)
        self.disable_btn(self.btn_stop)
        self.enable_btn(self.btn_chrome, self.launch_debug_chrome, "#44bd32")
        self.enable_btn(self.btn_edge, self.launch_debug_edge, "#0984e3")

        # --- 옵션 설정 ---
        option_frame = tk.Frame(root, bg="#f5f6fa")
        option_frame.pack(pady=5)
        
        self.use_beep = tk.BooleanVar(value=False)
        self.chk_beep = tk.Checkbutton(option_frame, text="스크롤 전 비프음 예고 사용", variable=self.use_beep, 
                                       font=("맑은 고딕", 10), bg="#f5f6fa", activebackground="#f5f6fa")
        self.chk_beep.pack()
        
        self.lbl_scroll_info = tk.Label(option_frame, text="(※강의창을 클릭하여 활성화된 경우 창이 스크롤 됨)", 
                                        font=("맑은 고딕", 9), bg="#f5f6fa", fg="#7f8fa6")
        self.lbl_scroll_info.pack()
        
        self.log_area = scrolledtext.ScrolledText(root, wrap=tk.WORD, font=("Consolas", 10), bg="#2f3640", fg="#f5f6fa")
        self.log_area.pack(padx=15, pady=15, fill=tk.BOTH, expand=True)
        
        self.log("=== 꼼클릭 프로그램이 시작되었습니다 ===")
        self.log(f"  ➔ [모니터 배율 감지] 시스템 배율: {DETECTED_SCALING*100:.0f}% (적용 접미사: '{DETECTED_SUFFIX or '원본'}')")
        if self.force_normal_mode:
            self.log("  ➔ [옵션 감지] -normal 옵션이 적용되었습니다. 정답 스캔을 차단하고 노말(랜덤) 모드로 동작합니다.")
        else:
            self.log("  ➔ [정답 스캔 활성] 크롬 원격 디버깅 모드 연동 시 지능형 정답 풀이가 동작합니다.")
        self.log("강의실 화면을 띄우고 강의 수강이 플레이 되도록 한 뒤, [1. 타겟 창 선택]을 누르세요.")
        
        # 기성 디버깅 브라우저가 이미 켜져 있는지 감지
        if not self.force_normal_mode:
            threading.Thread(target=self.check_existing_browser_thread, daemon=True).start()

    def check_existing_browser_thread(self):
        """이미 포트 9222에서 동작 중인 브라우저가 있는지 확인하여 자동 연동 및 버튼 회색화 처리를 수행합니다."""
        import urllib.request
        try:
            req = urllib.request.Request("http://127.0.0.1:9222/json")
            with urllib.request.urlopen(req, timeout=0.5) as resp:
                if resp.status == 200:
                    self.log("  ➔ [자동 감지] 이미 실행 중인 정답 스캔용 브라우저 창(포트 9222)이 유지되고 있습니다!")
                    self.log("    새 창을 띄울 필요 없이 [1. 타겟 창 선택]을 눌러 바로 연동하십시오.")
                    self.disable_btn(self.btn_chrome)
                    self.disable_btn(self.btn_edge)
        except:
            pass

    def enable_btn(self, btn, cmd, bg_color):
        btn.config(command=cmd, bg=bg_color, fg="white", cursor="hand2")
        
    def disable_btn(self, btn):
        btn.config(command=lambda: None, bg="#dcdde1", fg="#7f8fa6", cursor="arrow")

    def launch_debug_chrome(self):
        """정답 스캔이 가능한 원격 디버깅 모드로 독립된 새 크롬 창을 실행합니다."""
        # 1. 크롬 설치 경로 찾기
        paths = [
            os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
            os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe")
        ]
        chrome_path = None
        for p in paths:
            if os.path.exists(p):
                chrome_path = p
                break
                
        if not chrome_path:
            import winreg
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe")
                path_val, _ = winreg.QueryValueEx(key, "")
                winreg.CloseKey(key)
                if os.path.exists(path_val):
                    chrome_path = path_val
            except Exception:
                pass
                
        if not chrome_path:
            messagebox.showerror("크롬 미설치", "시스템에서 Google Chrome의 설치 경로를 찾을 수 없습니다.\n크롬이 설치되어 있는지 확인해 주세요.")
            return

        # 2. 독립형 유저 데이터 디렉토리 설정 (기존 크롬과 충돌 방지 및 다중 실행 가능)
        user_data = os.path.join(os.path.expandvars(r"%LocalAppData%"), "Google", "Chrome", "User Data", "GgomClickProfile")
        
        confirm = messagebox.askyesno(
            "정답 스캔 크롬 실행",
            "기존에 열려 있는 크롬 창과 간섭이 생기지 않도록,\n'정답 스캔 전용의 독립된 새 크롬 창'을 새로 실행합니다.\n\n"
            "새로 열린 크롬 창에서 교육 사이트에 로그인한 뒤 꼼클릭을 돌려주시면 100% 완벽한 정답 스캔이 작동합니다.\n\n"
            "지금 실행하시겠습니까?"
        )
        
        if confirm:
            try:
                import subprocess
                # 백그라운드로 비동기 크롬 실행
                cmd = f'"{chrome_path}" --remote-debugging-port=9222 --user-data-dir="{user_data}" --no-first-run --no-default-browser-check'
                subprocess.Popen(cmd, shell=True)
                self.log("[안내] 정답 스캔 전용 크롬 창이 성공적으로 실행되었습니다. 해당 창에서 로그인해 주세요!")
                # 버튼 비활성화 (회색 처리)
                self.disable_btn(self.btn_chrome)
                self.disable_btn(self.btn_edge)
            except Exception as e:
                messagebox.showerror("실행 실패", f"크롬을 실행하는 데 실패했습니다:\n{str(e)}")

    def launch_debug_edge(self):
        """정답 스캔이 가능한 원격 디버깅 모드로 독립된 새 엣지(Edge) 창을 실행합니다."""
        # 1. 엣지 설치 경로 찾기
        paths = [
            os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
            os.path.expandvars(r"%LocalAppData%\Microsoft\Edge\Application\msedge.exe")
        ]
        edge_path = None
        for p in paths:
            if os.path.exists(p):
                edge_path = p
                break
                
        if not edge_path:
            import winreg
            try:
                key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe")
                path_val, _ = winreg.QueryValueEx(key, "")
                winreg.CloseKey(key)
                if os.path.exists(path_val):
                    edge_path = path_val
            except Exception:
                pass
                
        if not edge_path:
            messagebox.showerror("엣지 미설치", "시스템에서 Microsoft Edge의 설치 경로를 찾을 수 없습니다.\n엣지가 설치되어 있는지 확인해 주세요.")
            return

        # 2. 독립형 유저 데이터 디렉토리 설정 (기존 엣지와 충돌 방지 및 다중 실행 가능)
        user_data = os.path.join(os.path.expandvars(r"%LocalAppData%"), "Microsoft", "Edge", "User Data", "GgomClickEdgeProfile")
        
        confirm = messagebox.askyesno(
            "정답 스캔 엣지 실행",
            "기존에 열려 있는 엣지 창과 간섭이 생기지 않도록,\n'정답 스캔 전용의 독립된 새 엣지(Edge) 창'을 새로 실행합니다.\n\n"
            "새로 열린 엣지 창에서 교육 사이트에 로그인한 뒤 꼼클릭을 돌려주시면 100% 완벽한 정답 스캔이 작동합니다.\n\n"
            "지금 실행하시겠습니까?"
        )
        
        if confirm:
            try:
                import subprocess
                # 백그라운드로 비동기 엣지 실행
                cmd = f'"{edge_path}" --remote-debugging-port=9222 --user-data-dir="{user_data}" --no-first-run'
                subprocess.Popen(cmd, shell=True)
                self.log("[안내] 정답 스캔 전용 엣지 창이 성공적으로 실행되었습니다. 해당 창에서 로그인해 주세요!")
                # 버튼 비활성화 (회색 처리)
                self.disable_btn(self.btn_chrome)
                self.disable_btn(self.btn_edge)
            except Exception as e:
                messagebox.showerror("실행 실패", f"엣지를 실행하는 데 실패했습니다:\n{str(e)}")

    def log(self, msg):
        self.root.after(0, self._log, msg)
        
    def _log(self, msg):
        self.log_area.insert(tk.END, msg + "\n")
        self.log_area.see(tk.END)

    def start_selection(self):
        self.disable_btn(self.btn_select)
        self.disable_btn(self.btn_start)
        self.log("\n[안내] 강의실 화면창을 한번 '클릭'해 주세요.")
        threading.Thread(target=self._selection_thread, daemon=True).start()
        
    def _selection_thread(self):
        initial_hwnd = win32gui.GetForegroundWindow()
        start_time = time.time()
        selected_hwnd = None
        
        while time.time() - start_time < 30:
            current_hwnd = win32gui.GetForegroundWindow()
            if (win32api.GetAsyncKeyState(win32con.VK_LBUTTON) & 0x8000) or (current_hwnd != initial_hwnd):
                
                hwnd = current_hwnd if current_hwnd != initial_hwnd else win32gui.WindowFromPoint(win32api.GetCursorPos())
                
                try:
                    while hwnd and win32gui.IsWindow(hwnd) and win32gui.GetParent(hwnd):
                        parent = win32gui.GetParent(hwnd)
                        if not win32gui.IsWindowVisible(parent): break
                        hwnd = parent
                except: pass
                
                if hwnd and win32gui.IsWindow(hwnd):
                    title = win32gui.GetWindowText(hwnd)
                    if title:
                        selected_hwnd = hwnd
                        
                        # 현재 시점에 보이는 렌더링 창(탭)을 찾아 고정
                        self.target_render_hwnd = hwnd
                        def fix_render_widget(child_hwnd, ctx):
                            try:
                                if win32gui.GetClassName(child_hwnd) == "Chrome_RenderWidgetHostHWND":
                                    if win32gui.IsWindowVisible(child_hwnd):
                                        self.target_render_hwnd = child_hwnd
                                        return False
                            except: pass
                            return True
                        try: win32gui.EnumChildWindows(hwnd, fix_render_widget, None)
                        except: pass
                        
                        self.log(f"\n[성공] 창이 선택되었습니다: {title}")
                        self.log("그리고, [2. 꼼클릭 시작]을 누르세요.")
                        break
            time.sleep(0.05)
            
        if selected_hwnd:
            self.target_hwnd = selected_hwnd
            self.selected_hwnd = selected_hwnd
            self.selected_title = title
            self.root.after(0, self._on_selection_success, title)
        else:
            self.log("[오류] 30초 동안 창 선택이 감지되지 않았습니다.")
            self.root.after(0, lambda: self.enable_btn(self.btn_select, self.start_selection, "#00a8ff"))
    def _on_selection_success(self, title):
        self.status_lbl.config(text=f"선택된 창: {title[:30]}...", fg="#4cd137")
        self.enable_btn(self.btn_select, self.start_selection, "#00a8ff")
        self.enable_btn(self.btn_start, self.start_auto, "#4cd137")

    def start_auto(self):
        if not self.target_hwnd or not win32gui.IsWindow(self.target_hwnd):
            messagebox.showerror("오류", "선택된 창이 유효하지 않습니다. 다시 선택해주세요.")
            return
            
        self.is_running = True
        self.disable_btn(self.btn_select)
        self.disable_btn(self.btn_start)
        self.enable_btn(self.btn_stop, self.stop_auto, "#e84118")
        self.log("\n=== 오토클릭 모니터링을 시작합니다 ===")
        keep_awake() # 절전 방지 시작
        
        threading.Thread(target=self._auto_thread, daemon=True).start()
        
    def stop_auto(self):
        self.is_running = False
        self.log("\n[알림] 꼼클릭 작동을 중지합니다.")
        self.enable_btn(self.btn_select, self.start_selection, "#00a8ff")
        self.enable_btn(self.btn_start, self.start_auto, "#4cd137")
        self.disable_btn(self.btn_stop)
        allow_sleep() # 절전 방지 해제

    def _find_target(self, screen, target, gray_screen=None, edge_screen=None, small_screen=None, small_edge=None):
        """피라미드 탐색을 통해 초고속으로 이미지를 매칭합니다. (2단계 검증)"""
        method = target["method"]
        max_val = 0
        max_loc = (0, 0)
        best_th, best_tw = 0, 0
        
        # 1. 고속 스캔용 데이터 준비
        is_edge = (method == "edge")
        t_screen = small_edge if is_edge else small_screen
        t_template = target.get("small_edge" if is_edge else "small_color")
        
        if t_screen is None or t_template is None:
            # 축소 본이 없으면 일반 방식으로 진행 (안전장치)
            return self._find_target_legacy(screen, target, gray_screen, edge_screen)

        orig_template = target["img_edge"] if is_edge else target["img_color"]
        orig_screen = edge_screen if is_edge else screen
        
        # 원본 템플릿의 해상도를 분석하여 크기가 작고 중요한 이미지인지 판별
        h_orig, w_orig = orig_template.shape[:2]
        is_small_target = (w_orig <= 220 or h_orig <= 100)

        # 2. 1단계: 축소 화면에서 고속 탐색 (0.5배율 기준)
        res_small = cv2.matchTemplate(t_screen, t_template, cv2.TM_CCOEFF_NORMED)
        _, m_val, _, m_loc = cv2.minMaxLoc(res_small)
        
        # 축소 화면에서 어느 정도 가능성이 보일 때만 2단계 정밀 검사 진행
        # 작은 타겟(말풍선 등)은 0.5배 축소 시 픽셀 뭉개짐(Aliasing)이 심하므로 검사 문턱값을 0.10으로 대폭 낮춤
        min_filter_threshold = 0.10 if is_small_target else 0.25
        if m_val < min_filter_threshold:
            return m_val, (0,0), 0, 0

        # 3. 2단계: 원래 해상도에서 정밀 검증 (DPI/브라우저 확대 대응을 위해 스케일 0.7배부터 1.5배까지 대폭 확장)
        # 자주 발생하는 배율(1.0, 0.9, 1.1, 0.8, 1.2)을 먼저 시도하여 즉시 반환하게 하고, 극단적인 배율(0.7, 1.3, 1.4, 1.5)은 순차 탐색
        scales = [1.0, 0.9, 1.1, 0.8, 1.2, 0.7, 1.3, 1.4, 1.5]
        for scale in scales:
            tw = int(orig_template.shape[1] * scale)
            th = int(orig_template.shape[0] * scale)
            if tw == 0 or th == 0: continue
            
            temp_scaled = cv2.resize(orig_template, (tw, th))
            if th > orig_screen.shape[0] or tw > orig_screen.shape[1]: continue
            
            res = cv2.matchTemplate(orig_screen, temp_scaled, cv2.TM_CCOEFF_NORMED)
            _, cur_val, _, cur_loc = cv2.minMaxLoc(res)
            
            if cur_val > max_val:
                max_val = cur_val
                max_loc = cur_loc
                best_th, best_tw = th, tw
                
            if max_val >= target["threshold"]:
                return max_val, max_loc, best_th, best_tw
                
        return max_val, max_loc, best_th, best_tw

    def _find_target_legacy(self, screen, target, gray_screen, edge_screen):
        """축소 본이 없을 때 사용하는 기본 탐색 로직"""
        method = target["method"]
        max_val = 0
        max_loc = (0, 0)
        best_th, best_tw = 0, 0
        
        methods_to_try = []
        if method == "edge": methods_to_try = [("edge", target["img_edge"], edge_screen)]
        elif method == "color": methods_to_try = [("color", target["img_color"], screen)]
        else: methods_to_try = [("color", target["img_color"], screen), ("edge", target["img_edge"], edge_screen)]
        
        # 레거시 탐색 알고리즘에서도 동일하게 스케일 탐색 범위를 0.7 ~ 1.5배로 확장 적용
        scales = [1.0, 0.9, 1.1, 0.8, 1.2, 0.7, 1.3, 1.4, 1.5]
        for scale in scales:
            for m_type, template_img, target_screen in methods_to_try:
                if target_screen is None: continue
                tw = int(template_img.shape[1] * scale)
                th = int(template_img.shape[0] * scale)
                temp_scaled = cv2.resize(template_img, (tw, th))
                res = cv2.matchTemplate(target_screen, temp_scaled, cv2.TM_CCOEFF_NORMED)
                _, v, _, l = cv2.minMaxLoc(res)
                if v > max_val:
                    max_val, max_loc, best_th, best_tw = v, l, th, tw
                if max_val >= target["threshold"]: return max_val, max_loc, best_th, best_tw
        return max_val, max_loc, best_th, best_tw

    def _perform_click(self, hwnd, target, max_loc, best_th, best_tw, max_val, immediate=False):
        """대상 좌표를 계산하고 지연 시간 후 클릭을 수행합니다. (강력 활성화 방지)"""
        self.log(f"[{time.strftime('%H:%M:%S')}] !!! {target['name']} 발견 (정확도: {max_val:.2f}) !!!")
        
        # 실시간으로 렌더링 위젯 다시 확인 (탭 이동 대응)
        render_hwnd = hwnd
        def find_render(child_hwnd, ctx):
            nonlocal render_hwnd
            if win32gui.GetClassName(child_hwnd) == "Chrome_RenderWidgetHostHWND":
                if win32gui.IsWindowVisible(child_hwnd):
                    render_hwnd = child_hwnd
                    return False
            return True
        try: win32gui.EnumChildWindows(hwnd, find_render, None)
        except: pass

        win_x = max_loc[0] + best_tw // 2 + random.randint(-12, 12)
        
        # 동적 오프셋 계산: 검출된 이미지의 배율에 따라 클릭 거리 조절
        orig_h = target["img_color"].shape[0]
        scale_factor = best_th / orig_h if orig_h > 0 else 1.0
        offset_y = target.get("click_offset_y", 0) * scale_factor
        
        win_y = max_loc[1] + best_th // 2 + int(offset_y) + random.randint(-12, 12)
        
        rect = win32gui.GetWindowRect(hwnd)
        screen_x = rect[0] + win_x
        screen_y = rect[1] + win_y
        client_x, client_y = win32gui.ScreenToClient(render_hwnd, (screen_x, screen_y))
        
        if not immediate:
            delay = random.uniform(2.0, 7.0)
            self.log(f"  -> {delay:.2f}초 후 클릭합니다...")
            for _ in range(int(delay * 10)):
                if not self.is_running: return False
                time.sleep(0.1)
        else:
            # [스텔스 보안 강화]: 완전 0초 클릭은 매크로 탐지(Anti-bot)에 걸릴 극히 희박한 위험이 있으므로,
            # 사람이 눈으로 보고 마우스를 가장 빠르게 누르는 수준의 초고속 반사 신경 지연(0.15초 ~ 0.35초)을 무작위로 주입합니다.
            micro_delay = random.uniform(0.15, 0.35)
            self.log(f"  -> [즉시 클릭] 탐지 방지용 초미세 지연({micro_delay:.2f}초) 적용 후 즉시 클릭합니다.")
            time.sleep(micro_delay)
            
        if not self.is_running: return False
        
        # --- 강력 창 활성화 방지 ---
        prev_fg = win32gui.GetForegroundWindow()
        
        # Z-순서 맨 아래로 고정
        try: win32gui.SetWindowPos(hwnd, win32con.HWND_BOTTOM, 0, 0, 0, 0, 
                                  win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)
        except: pass

        background_click(render_hwnd, client_x, client_y)
        
        # [호버 해제] 신규 선다형 선택지(layer4_target4~7)를 클릭한 경우 마우스를 왼쪽으로 150px 이동 처리
        if any(x in target.get("path", "") for x in ["layer4_target4", "layer4_target5", "layer4_target6", "layer4_target7"]):
            self.log("  -> [호버 해제] 마우스 포인터를 가상으로 왼쪽 150px 위치로 이동시킵니다.")
            move_x = max(10, client_x - 150)
            move_y = client_y
            move_lParam = win32api.MAKELONG(move_x, move_y)
            win32gui.PostMessage(render_hwnd, win32con.WM_SETCURSOR, render_hwnd, win32api.MAKELONG(win32con.HTCLIENT, win32con.WM_MOUSEMOVE))
            win32gui.PostMessage(render_hwnd, win32con.WM_MOUSEMOVE, 0, move_lParam)
        
        # 포커스 강제 복구 (필요시 시스템 권한 사용)
        time.sleep(0.15)
        curr_fg = win32gui.GetForegroundWindow()
        if curr_fg != prev_fg and prev_fg != 0:
            try:
                # 간단한 복구 시도
                win32gui.SetForegroundWindow(prev_fg)
                # 실패 대비: 윈도우 키 등을 활용한 강제성 부여 (복잡하므로 생략 가능하나 우선 기본 복구 강화)
            except: pass
            
        self.log("  -> 클릭 완료!")
        return True

    def _perform_multi_choice_click(self, hwnd, target, max_loc, best_th, best_tw, max_val, ans_num, immediate=False):
        """선다형 퀴즈에서 선택한 번호(1~4)의 좌표를 계산하여 해당 위치에 백그라운드 클릭을 수행합니다."""
        self.log(f"[{time.strftime('%H:%M:%S')}] !!! {target['name']} - [{ans_num}]번 선택지 정밀 클릭 시작 !!!")
        
        # 실시간으로 렌더링 위젯 다시 확인 (탭 이동 대응)
        render_hwnd = hwnd
        def find_render(child_hwnd, ctx):
             nonlocal render_hwnd
             if win32gui.GetClassName(child_hwnd) == "Chrome_RenderWidgetHostHWND":
                 if win32gui.IsWindowVisible(child_hwnd):
                     render_hwnd = child_hwnd
                     return False
             return True
        try: win32gui.EnumChildWindows(hwnd, find_render, None)
        except: pass

        # 가로 클릭 위치: 대상 이미지 가로폭의 중앙 부근 (정교한 타겟팅을 위해 지터 범위를 최소화)
        win_x = max_loc[0] + best_tw // 2 + random.randint(-3, 3)
        
        # 세로 클릭 위치: 227px 높이 기준 정밀 분석된 26px 시작 + 59px 간격 공식 적용
        # 1. 원래 높이(227px) 대비 실제 매칭된 높이(best_th)의 배율 계산
        scale_factor = best_th / 227.0
        
        # 2. ans_num(1~4)에 해당하는 정교한 y 좌표 오프셋 계산 (오프셋: 1번=26px, 2번=85px, 3번=144px, 4번=203px)
        orig_y = 26.0 + (ans_num - 1) * 59.0
        offset_y = orig_y * scale_factor
        
        win_y = max_loc[1] + int(offset_y) + random.randint(-2, 2)
        
        rect = win32gui.GetWindowRect(hwnd)
        screen_x = rect[0] + win_x
        screen_y = rect[1] + win_y
        client_x, client_y = win32gui.ScreenToClient(render_hwnd, (screen_x, screen_y))
        
        if not immediate:
            delay = random.uniform(2.0, 5.0)
            self.log(f"  -> [{ans_num}]번 선택지를 {delay:.2f}초 후 클릭합니다...")
            for _ in range(int(delay * 10)):
                if not self.is_running: return False
                time.sleep(0.1)
        else:
            micro_delay = random.uniform(0.15, 0.35)
            self.log(f"  -> [즉시 클릭] 탐지 방지용 초미세 지연({micro_delay:.2f}초) 적용 후 [{ans_num}]번 선택지를 클릭합니다.")
            time.sleep(micro_delay)
            
        if not self.is_running: return False
        
        # --- 강력 창 활성화 방지 ---
        prev_fg = win32gui.GetForegroundWindow()
        
        # Z-순서 맨 아래로 고정
        try: win32gui.SetWindowPos(hwnd, win32con.HWND_BOTTOM, 0, 0, 0, 0, 
                                  win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)
        except: pass

        background_click(render_hwnd, client_x, client_y)
        
        # 포커스 강제 복구
        time.sleep(0.15)
        curr_fg = win32gui.GetForegroundWindow()
        if curr_fg != prev_fg and prev_fg != 0:
            try: win32gui.SetForegroundWindow(prev_fg)
            except: pass
            
        self.log(f"  -> [{ans_num}]번 선택지 클릭 완료!")
        return True

    def _get_answer_from_cdp(self):
        """Chrome DevTools Protocol(CDP)을 통해 브라우저 메모리의 quizInfo 정답값을 획득합니다."""
        if getattr(self, "force_normal_mode", False):
            return None
        try:
            # 1. 포트 9222에서 활성화된 디버깅 탭 목록 조회
            req = urllib.request.Request("http://127.0.0.1:9222/json")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                tabs = json.loads(resp.read().decode())
                
            # 2. 관련 있는 탭 찾기
            target_tab = None
            for tab in tabs:
                title = tab.get("title", "")
                url = tab.get("url", "")
                if "neti.go.kr" in url or "sco" in url or "quiz" in url or tab.get("type") == "page":
                    target_tab = tab
                    # 학습 사이트 도메인이 들어있다면 즉시 채택
                    if "neti.go.kr" in url or "sco" in url:
                        break
                        
            if not target_tab:
                return None
                
            ws_url = target_tab.get("webSocketDebuggerUrl")
            if not ws_url:
                return None
                
            # 3. 소켓 기반 초경량 WebSocket 연결 수립 (RFC 6455 규격)
            parsed = urllib.parse.urlparse(ws_url)
            host = parsed.hostname
            port = parsed.port or 9222
            path = parsed.path
            
            s = socket.create_connection((host, port), timeout=2.0)
            
            # WebSocket 핸드쉐이크 요청 전송
            key = "dGhlIHNhbXBsZSBub25jZQ=="  # 고정 nonce 키
            handshake = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: {host}:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            )
            s.sendall(handshake.encode())
            
            # 핸드쉐이크 응답 완료 대기
            resp_data = b""
            while b"\r\n\r\n" not in resp_data:
                chunk = s.recv(1024)
                if not chunk: break
                resp_data += chunk
                
            # 4. CDP 명령어 텍스트 프레임 인코딩 및 전송 (Client-to-Server 프레임은 무조건 Mask를 씌워야 함)
            payload = json.dumps({
                "id": 1004,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": "(function(){ try{ if(typeof quizInfo !== 'undefined' && quizInfo.length > 0) return quizInfo[0].answer; }catch(e){} return null; })()",
                    "returnByValue": True
                }
            })
            payload_bytes = payload.encode('utf-8')
            
            # WebSocket 프레임 작성
            frame = bytearray()
            frame.append(0x81)  # FIN=1, Opcode=1 (Text Frame)
            
            length = len(payload_bytes)
            if length <= 125:
                frame.append(length | 0x80)  # Masked Bit = 1
            elif length <= 65535:
                frame.append(126 | 0x80)
                frame.extend(length.to_bytes(2, byteorder='big'))
            else:
                frame.append(127 | 0x80)
                frame.extend(length.to_bytes(8, byteorder='big'))
                
            # 4바이트 마스크 키 무작위 생성
            mask_key = b"\xde\xad\xbe\xef"
            frame.extend(mask_key)
            
            # 마스킹 처리된 페이로드 데이터 추가
            masked_payload = bytearray(length)
            for i in range(length):
                masked_payload[i] = payload_bytes[i] ^ mask_key[i % 4]
            frame.extend(masked_payload)
            
            s.sendall(frame)
            
            # 5. 응답 수신 및 디코딩
            res_frame = s.recv(4096)
            s.close()
            
            # WebSocket 프레임 언마스킹 파싱 (Server-to-Client 프레임은 Mask가 없음)
            if len(res_frame) < 2: return None
            first_byte = res_frame[0]
            second_byte = res_frame[1]
            
            opcode = first_byte & 0x0F
            if opcode != 1: return None
            
            payload_len = second_byte & 0x7F
            idx = 2
            if payload_len == 126:
                payload_len = int.from_bytes(res_frame[2:4], byteorder='big')
                idx = 4
            elif payload_len == 127:
                payload_len = int.from_bytes(res_frame[2:10], byteorder='big')
                idx = 10
                
            res_payload = res_frame[idx:idx+payload_len].decode('utf-8', errors='ignore')
            res_json = json.loads(res_payload)
            
            # CDP 결과에서 값 추출
            val = res_json.get("result", {}).get("result", {}).get("value")
            return val
        except Exception:
            return None

    def _solve_multi_choice_via_cdp(self):
        """CDP를 통해 선다형 퀴즈의 정답을 파악하거나 랜덤으로 1,2,3,4 중 하나를 선택하여 클릭합니다."""
        if getattr(self, "force_normal_mode", False):
            return None
        try:
            # 1. 포트 9222에서 활성화된 디버깅 탭 목록 조회
            req = urllib.request.Request("http://127.0.0.1:9222/json")
            with urllib.request.urlopen(req, timeout=1.0) as resp:
                tabs = json.loads(resp.read().decode())
                
            target_tab = None
            for tab in tabs:
                title = tab.get("title", "")
                url = tab.get("url", "")
                if "neti.go.kr" in url or "sco" in url or "quiz" in url or tab.get("type") == "page":
                    target_tab = tab
                    if "neti.go.kr" in url or "sco" in url:
                        break
                        
            if not target_tab:
                return None
                
            ws_url = target_tab.get("webSocketDebuggerUrl")
            if not ws_url:
                return None
                
            parsed = urllib.parse.urlparse(ws_url)
            host = parsed.hostname
            port = parsed.port or 9222
            path = parsed.path
            
            s = socket.create_connection((host, port), timeout=2.0)
            
            # WebSocket 핸드쉐이크
            key = "dGhlIHNhbXBsZSBub25jZQ=="
            handshake = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: {host}:{port}\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            )
            s.sendall(handshake.encode())
            
            resp_data = b""
            while b"\r\n\r\n" not in resp_data:
                chunk = s.recv(1024)
                if not chunk: break
                resp_data += chunk
                
            # JavaScript 실행 코드 (퀴즈 윈도우 찾기 -> 정답 조회 -> 선택 및 클릭)
            js_code = """
            (function() {
                function findQuizInWindow(win) {
                    try {
                        if (win.quizInfo && win.quizInfo.length > 0) {
                            return { win: win, quizInfo: win.quizInfo };
                        }
                        for (let i = 0; i < win.frames.length; i++) {
                            let res = findQuizInWindow(win.frames[i]);
                            if (res) return res;
                        }
                    } catch (e) {}
                    return null;
                }

                let quizData = findQuizInWindow(window);
                let targetWin = quizData ? quizData.win : window;
                let quizInfo = quizData ? quizData.quizInfo : null;

                let ans = null;
                if (quizInfo && quizInfo[0] && quizInfo[0].answer) {
                    ans = String(quizInfo[0].answer).trim();
                }
                
                // 1,2,3,4 중 하나가 아니거나 없으면 랜덤 선택
                let is_random = false;
                if (!ans || !["1", "2", "3", "4"].includes(ans)) {
                    ans = String(Math.floor(Math.random() * 4) + 1);
                    is_random = true;
                }
                
                let ansNum = parseInt(ans);
                let doc = targetWin.document;
                
                // A안: 표준 함수 호출
                let fnNames = ['selectAnswer', 'checkAnswer', 'quizSelect', 'clickAnswer', 'setAnswer', 'fn_select', 'selectQuiz', 'chooseAnswer'];
                for (let fnName of fnNames) {
                    if (typeof targetWin[fnName] === 'function') {
                        try {
                            targetWin[fnName](ansNum);
                            return {success: true, ans: ans, method: "function_" + fnName, is_random: is_random};
                        } catch(e) {}
                    }
                }
                
                // B안: radio/checkbox 클릭
                let inputs = doc.querySelectorAll('input[type="radio"], input[type="checkbox"]');
                if (inputs.length >= 4) {
                    try {
                        inputs[ansNum - 1].click();
                        return {success: true, ans: ans, method: "input_click", is_random: is_random};
                    } catch(e) {}
                }
                
                // C안: ID 및 클래스 기반 셀렉터 클릭
                let selectors = [
                    `#choice${ans}`, `#ans${ans}`, `#item${ans}`, `#num${ans}`, `#btn${ans}`, `#q${ans}`,
                    `.choice${ans}`, `.ans${ans}`, `.item${ans}`, `.num${ans}`, `.btn${ans}`, `.q${ans}`,
                    `[id*="choice"][id*="${ans}"]`, `[class*="choice"][class*="${ans}"]`,
                    `[id*="ans"][id*="${ans}"]`, `[class*="ans"][class*="${ans}"]`
                ];
                for (let sel of selectors) {
                    let el = doc.querySelector(sel);
                    if (el) {
                        try {
                            el.click();
                            return {success: true, ans: ans, method: "selector_" + sel, is_random: is_random};
                        } catch(e) {}
                    }
                }
                
                // D안: 텍스트 일치 엘리먼트 클릭
                let allEl = doc.querySelectorAll('a, button, li, div, span, img');
                for (let el of allEl) {
                    if (el.textContent.trim() === ans) {
                        try {
                            el.click();
                            return {success: true, ans: ans, method: "text_match", is_random: is_random};
                        } catch(e) {}
                    }
                }
                
                return {success: false, ans: ans, method: "none", is_random: is_random};
            })()
            """
            
            payload = json.dumps({
                "id": 1005,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": js_code,
                    "returnByValue": True
                }
            })
            payload_bytes = payload.encode('utf-8')
            
            # WebSocket 프레임
            frame = bytearray()
            frame.append(0x81)
            length = len(payload_bytes)
            if length <= 125:
                frame.append(length | 0x80)
            elif length <= 65535:
                frame.append(126 | 0x80)
                frame.extend(length.to_bytes(2, byteorder='big'))
            else:
                frame.append(127 | 0x80)
                frame.extend(length.to_bytes(8, byteorder='big'))
                
            mask_key = b"\xde\xad\xbe\xef"
            frame.extend(mask_key)
            
            masked_payload = bytearray(length)
            for i in range(length):
                masked_payload[i] = payload_bytes[i] ^ mask_key[i % 4]
            frame.extend(masked_payload)
            
            s.sendall(frame)
            
            res_frame = s.recv(4096)
            s.close()
            
            if len(res_frame) < 2: return None
            first_byte = res_frame[0]
            second_byte = res_frame[1]
            opcode = first_byte & 0x0F
            if opcode != 1: return None
            
            payload_len = second_byte & 0x7F
            idx = 2
            if payload_len == 126:
                payload_len = int.from_bytes(res_frame[2:4], byteorder='big')
                idx = 4
            elif payload_len == 127:
                payload_len = int.from_bytes(res_frame[2:10], byteorder='big')
                idx = 10
                
            res_payload = res_frame[idx:idx+payload_len].decode('utf-8', errors='ignore')
            res_json = json.loads(res_payload)
            
            val = res_json.get("result", {}).get("result", {}).get("value")
            return val
        except Exception as e:
            self.log(f"  -> CDP를 통한 선다형 풀이 중 오류 발생: {e}")
            return None

    def _auto_thread(self):
        global LAST_SCROLL_TIME, NEXT_SCROLL_INTERVAL
        LAST_SCROLL_TIME = time.time()
        hwnd = self.target_hwnd
        
        # 시작 버튼 클릭 후 3~7초 랜덤 대기
        start_delay = random.uniform(3.0, 7.0)
        self.log(f"  -> {start_delay:.1f}초 후 모니터링을 시작합니다...")
        for _ in range(int(start_delay * 10)):
            if not self.is_running: return
            time.sleep(0.1)
            
        while self.is_running:
            try:
                if not win32gui.IsWindow(hwnd):
                    self.log("[알림] 대상 창이 닫혔습니다. 모니터링을 종료합니다.")
                    self.root.after(0, self.stop_auto)
                    break
                    
                if time.time() - LAST_SCROLL_TIME > NEXT_SCROLL_INTERVAL:
                    # 현재 활성화된 창 저장 (나중에 복구하기 위함)
                    prev_foreground = win32gui.GetForegroundWindow()
                    is_target_foreground = (prev_foreground == hwnd)
                    
                    # 스크롤 전 타겟 창이 유효한지 확인
                    current_title = win32gui.GetWindowText(hwnd)
                    is_same_window = win32gui.IsWindow(hwnd) and (getattr(self, 'selected_title', "")[:10] in current_title)
                    
                    if is_same_window:
                        # [포커스 전환] 타겟 창이 활성화되어 있지 않다면 강제로 활성화
                        if not is_target_foreground:
                            self.log(f"  [안내] 스텔스 활동을 위해 타겟 창을 잠시 활성화합니다.")
                            try:
                                # 최소화 상태라면 복원
                                if win32gui.IsIconic(hwnd):
                                    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                                # 창을 맨 앞으로 가져오기
                                win32gui.SetForegroundWindow(hwnd)
                                time.sleep(0.5) # 전환 대기
                            except Exception:
                                pass

                        if self.use_beep.get():
                            for i in range(5):
                                if not self.is_running: break
                                self.log(f"  [알림] 스크롤 시작 {5-i}초 전...")
                                winsound.Beep(800, 300)
                                time.sleep(0.7)
                                
                        self.log(f"[{time.strftime('%H:%M:%S')}] --- 스텔스 활동: [{current_title}] 스크롤 중 ---")
                        
                        # 렌더링 위젯 재탐색 후 스크롤
                        r_hwnd = hwnd
                        def fr(c, ctx):
                            nonlocal r_hwnd
                            if win32gui.GetClassName(c) == "Chrome_RenderWidgetHostHWND":
                                if win32gui.IsWindowVisible(c): r_hwnd = c; return False
                            return True
                        try: win32gui.EnumChildWindows(hwnd, fr, None)
                        except Exception: pass
                        
                        background_scroll(hwnd, r_hwnd)
                        self.log("  -> 스크롤 완료 (원위치)")
                        
                        # [포커스 복구] 이전에 작업하던 창이 있었다면 다시 그 창으로 돌아감
                        if not is_target_foreground and prev_foreground != 0 and win32gui.IsWindow(prev_foreground):
                            self.log(f"  [안내] 다시 이전 작업 창으로 복구합니다.")
                            try:
                                win32gui.SetForegroundWindow(prev_foreground)
                            except Exception:
                                pass

                        LAST_SCROLL_TIME = time.time()
                        NEXT_SCROLL_INTERVAL = random.uniform(60, 120)
                    else:
                        self.log("[알림] 선택된 타겟 창(탭)이 아니어서 스텔스 스크롤을 건너뜁니다.")
                        LAST_SCROLL_TIME = time.time()
                    
                screen = capture_window_color(hwnd)
                if screen is None:
                    time.sleep(1)
                    continue
                    
                self.log(f"[{time.strftime('%H:%M:%S')}] --- 화면 검사 중... ---")
                
                # 성능 최적화 및 템플릿과의 일관성을 위해 Canny 임계값 통일 (50, 150)
                gray_screen = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
                edge_screen = cv2.Canny(gray_screen, 50, 150) 
                
                # 엣지 보강
                kernel = np.ones((2, 2), np.uint8)
                edge_screen = cv2.dilate(edge_screen, kernel, iterations=1)
                
                # 피라미드 탐색용 축소 화면 생성 (0.5배)
                small_screen = cv2.resize(screen, (0,0), fx=0.5, fy=0.5)
                small_edge = cv2.resize(edge_screen, (0,0), fx=0.5, fy=0.5)
                
                # --- [특수 로직] 종료 감지 (Layer 1 Target 6 & 7) ---
                t6 = next((t for t in TARGET_IMAGES if "layer1_target6" in t["path"]), None)
                t7 = next((t for t in TARGET_IMAGES if "layer1_target7" in t["path"]), None)
                
                if t6 and t7:
                    v6, l6, th6, tw6 = self._find_target(screen, t6, gray_screen, edge_screen, small_screen, small_edge)
                    if v6 >= t6["threshold"]:
                        self.log(f"[{time.strftime('%H:%M:%S')}] !!! 모든 강의 종료 감지 (target6 발견, 정확도: {v6:.2f}) !!!")
                        
                        # target7 (확인/종료 버튼) 검색
                        v7, l7, th7, tw7 = self._find_target(screen, t7, gray_screen, edge_screen, small_screen, small_edge)
                        if v7 >= t7["threshold"]:
                            self.log(f"  -> {t7['name']} 클릭 후 프로그램을 중지합니다.")
                            if self._perform_click(hwnd, t7, l7, th7, tw7, v7):
                                time.sleep(2)
                                self.root.after(0, self.stop_auto)
                                return
                        else:
                            self.log(f"  -> 종료 메세지는 확인되었으나 클릭 버튼(target7)을 찾지 못했습니다.")

                # --- [특수 로직] Layer 2 말풍선 조건부 검사 ---
                t3 = next((t for t in TARGET_IMAGES if "layer2_target3" in t["path"]), None)
                t4 = next((t for t in TARGET_IMAGES if "layer2_target4" in t["path"]), None)
                
                l2_clicked = False
                if t3 and t4:
                    # 1. 말풍선(t3) 0.70 시도
                    v3, l3, th3, tw3 = self._find_target(screen, t3, gray_screen, edge_screen, small_screen, small_edge)
                    if v3 >= 0.70:
                        self.log(f"  -> [1단계] {t3['name']} 0.70 통과 (정확도: {v3:.2f})")
                        if self._perform_click(hwnd, t3, l3, th3, tw3, v3): l2_clicked = True
                    
                    if not l2_clicked:
                        # 2. 통합(t4) 0.60 시도
                        v4, l4, th4, tw4 = self._find_target(screen, t4, gray_screen, edge_screen, small_screen, small_edge)
                        if v4 >= 0.60:
                            self.log(f"  -> [2단계] {t4['name']} 0.60 포착 (정확도: {v4:.2f}) -> t3 재검증...")
                            # 3. 말풍선(t3) 0.69 재검사
                            v3_2, l3_2, th3_2, tw3_2 = self._find_target(screen, t3, gray_screen, edge_screen, small_screen, small_edge)
                            if v3_2 >= 0.69:
                                self.log(f"  -> [3단계] {t3['name']} 0.69 재검증 성공 (정확도: {v3_2:.2f})")
                                if self._perform_click(hwnd, t3, l3_2, th3_2, tw3_2, v3_2): l2_clicked = True
                            else:
                                self.log(f"  -> [3단계] t3 미달 -> {t4['name']} 최종 클릭 (정확도: {v4:.2f})")
                                if self._perform_click(hwnd, t4, l4, th4, tw4, v4): l2_clicked = True
                
                if l2_clicked:
                    # [특수 로직 1] layer2_target2.png (OX 진입 방지/스킵 버튼) 실시간 초고속 감지
                    t2 = next((t for t in TARGET_IMAGES if "layer2_target2" in t["path"]), None)
                    t2_detected = False
                    if t2:
                        self.log("  -> [실시간 모니터링] 최대 5초 동안 layer2_target2.png(OX 진입방지) 출현을 초고속 감시합니다...")
                        start_monitor = time.time()
                        while time.time() - start_monitor < 5.0:
                            if not self.is_running: break
                            
                            # 초고속 화면 캡처 및 타겟 매칭
                            mon_screen = capture_window_color(hwnd)
                            if mon_screen is not None:
                                mon_gray = cv2.cvtColor(mon_screen, cv2.COLOR_BGR2GRAY)
                                mon_edge = cv2.Canny(mon_gray, 50, 150)
                                mon_kernel = np.ones((2, 2), np.uint8)
                                mon_edge = cv2.dilate(mon_edge, mon_kernel, iterations=1)
                                mon_small = cv2.resize(mon_screen, (0,0), fx=0.5, fy=0.5)
                                mon_small_edge = cv2.resize(mon_edge, (0,0), fx=0.5, fy=0.5)
                                
                                v2, l2, th2, tw2 = self._find_target(mon_screen, t2, mon_gray, mon_edge, mon_small, mon_small_edge)
                                if v2 >= t2["threshold"]:
                                    self.log(f"  -> [초대박] layer2_target2.png 감지 성공! (정확도: {v2:.2f}) 즉시 클릭하여 OX 진입을 방지하고 스킵합니다.")
                                    if self._perform_click(hwnd, t2, l2, th2, tw2, v2, immediate=True):
                                        t2_detected = True
                                        break
                            time.sleep(0.15) # 150ms 간격으로 빠르게 모니터링
                            
                    # 만약 t2를 성공적으로 검출하여 클릭했다면 대기 시간 단축
                    if t2_detected:
                        post_delay = random.uniform(8.0, 12.0)
                        self.log(f"  -> OX 진입 방지 성공 완료! {post_delay:.1f}초 대기 후 다음 주기로...")
                    else:
                        post_delay = random.uniform(12.0, 17.0)
                        self.log(f"  -> {post_delay:.1f}초 대기 후 다음 주기로...")
                        
                    for _ in range(int(post_delay * 10)):
                        if not self.is_running: break
                        time.sleep(0.1)
                        
                    # t2를 검출하지 못했다면 기존의 30초 추가 대기 수행
                    if not t2_detected:
                        self.log(f"[{time.strftime('%H:%M:%S')}] --- 30초 대기 중 ---")
                        for _ in range(300):
                            if not self.is_running: break
                            time.sleep(0.1)
                    continue
 
                # --- [특수 로직 2-1] 최우선 순위 신규 퀴즈 감지 (layer3_target3) ---
                t3_3 = next((t for t in TARGET_IMAGES if "layer3_target3" in t["path"]), None)
                new_quiz_handled = False
                if t3_3:
                    v3_3, l3_3, th3_3, tw3_3 = self._find_target(screen, t3_3, gray_screen, edge_screen, small_screen, small_edge)
                    if v3_3 >= t3_3["threshold"]:
                        self.log(f"[{time.strftime('%H:%M:%S')}] !!! 신규 퀴즈 화면 감지 (layer3_target3 발견, 정확도: {v3_3:.2f}) !!!")
                        
                        # 1. OX 퀴즈 여부 확인 (기존 OX 퀴즈 감지 대상인 layer3_target5 확인)
                        t_ox = next((t for t in TARGET_IMAGES if "layer3_target5" in t["path"]), None)
                        is_ox_quiz = False
                        if t_ox:
                            v_ox, _, _, _ = self._find_target(screen, t_ox, gray_screen, edge_screen, small_screen, small_edge)
                            if v_ox >= t_ox["threshold"]:
                                is_ox_quiz = True
                                
                        if is_ox_quiz:
                            self.log("  -> OX 퀴즈 화면으로 판별되었습니다. 기존 OX 퀴즈 로직을 연계 수행합니다.")
                            # new_quiz_handled = False 상태를 유지하여 아래의 기존 [특수 로직 2]가 실행되도록 유도함
                        else:
                            # 2. 선다형 퀴즈 판별 및 동시 감지 검사
                            t_multi = next((t for t in TARGET_IMAGES if "layer4_target3" in t["path"]), None)
                            multi_detected = False
                            if t_multi:
                                v_multi, _, _, _ = self._find_target(screen, t_multi, gray_screen, edge_screen, small_screen, small_edge)
                                if v_multi >= t_multi["threshold"]:
                                    multi_detected = True
                            
                            # layer4_target4 ~ 7 동시 검출 수행
                            found_options = []
                            for key in ["layer4_target4", "layer4_target5", "layer4_target6", "layer4_target7"]:
                                t_sub = next((t for t in TARGET_IMAGES if key in t["path"]), None)
                                if t_sub:
                                    val, loc, th, tw = self._find_target(screen, t_sub, gray_screen, edge_screen, small_screen, small_edge)
                                    if val >= t_sub["threshold"]:
                                        found_options.append((t_sub, loc, th, tw, val))
                            
                            # 조건 만족 검사: layer4_target3이 발견되었거나, 신규 선택지(4~7) 중 3개 이상 동시 발견되었을 때
                            if multi_detected or len(found_options) >= 3:
                                self.log(f"  -> 신규 선다형 퀴즈 조건 충족 (multi_detected: {multi_detected}, 4~7 검출: {len(found_options)}개)")
                                if len(found_options) > 0:
                                    # 감지된 선택지 중 아무거나 무작위 1개 선택하여 클릭
                                    chosen_opt = random.choice(found_options)
                                    t_chosen, l_chosen, th_chosen, tw_chosen, v_chosen = chosen_opt
                                    self.log(f"  -> 무작위 선택 클릭 대상: [{t_chosen['name']}] (정확도: {v_chosen:.2f})")
                                    
                                    if self._perform_click(hwnd, t_chosen, l_chosen, th_chosen, tw_chosen, v_chosen):
                                        # 클릭 후 다음 페이지로 넘어가기 위해 실시간으로 layer2_target2.png(넘어가기) 모니터링 후 클릭
                                        time.sleep(1.5)
                                        t2 = next((t for t in TARGET_IMAGES if "layer2_target2" in t["path"]), None)
                                        if t2:
                                            self.log("  -> [실시간 모니터링] 최대 5초 동안 layer2_target2.png(넘어가기) 출현을 감시합니다...")
                                            start_mon = time.time()
                                            while time.time() - start_mon < 5.0:
                                                if not self.is_running: break
                                                mon_screen = capture_window_color(hwnd)
                                                if mon_screen is not None:
                                                    mon_gray = cv2.cvtColor(mon_screen, cv2.COLOR_BGR2GRAY)
                                                    mon_edge = cv2.Canny(mon_gray, 50, 150)
                                                    mon_kernel = np.ones((2, 2), np.uint8)
                                                    mon_edge = cv2.dilate(mon_edge, mon_kernel, iterations=1)
                                                    mon_small = cv2.resize(mon_screen, (0,0), fx=0.5, fy=0.5)
                                                    mon_small_edge = cv2.resize(mon_edge, (0,0), fx=0.5, fy=0.5)
                                                    
                                                    v2, l2, th2, tw2 = self._find_target(mon_screen, t2, mon_gray, mon_edge, mon_small, mon_small_edge)
                                                    if v2 >= t2["threshold"]:
                                                        self.log(f"  -> [성공] 신규 선다형 퀴즈 처리 완료 후 layer2_target2.png 검출! (정확도: {v2:.2f}) 즉시 클릭하고 넘어갑니다.")
                                                        self._perform_click(hwnd, t2, l2, th2, tw2, v2, immediate=True)
                                                        break
                                                time.sleep(0.15)
                                                
                                        new_quiz_handled = True
                                else:
                                    self.log("  -> 선다형 퀴즈 화면은 감지되었으나, 클릭 가능한 선택지(layer4_target4~7)를 전혀 찾지 못했습니다.")
                            
                            # 신규 선다형 퀴즈가 성공적으로 처리되었다면 대기 시간을 거쳐 다음 루프로 건너뜁니다.
                            if new_quiz_handled:
                                post_delay = random.uniform(12.0, 17.0)
                                self.log(f"  -> {post_delay:.1f}초 대기 후 다음 주기로...")
                                for _ in range(int(post_delay * 10)):
                                    if not self.is_running: break
                                    time.sleep(0.1)
                                continue

                # --- [특수 로직 2] OX 퀴즈 감지 및 랜덤 대처 (layer3_target5, layer4_target1 & layer4_target2) ---
                t_ox = next((t for t in TARGET_IMAGES if "layer3_target5" in t["path"]), None)
                t_o = next((t for t in TARGET_IMAGES if "layer4_target1" in t["path"]), None)
                t_x = next((t for t in TARGET_IMAGES if "layer4_target2" in t["path"]), None)
                
                ox_quiz_detected = False
                if t_ox:
                    v_ox, l_ox, th_ox, tw_ox = self._find_target(screen, t_ox, gray_screen, edge_screen, small_screen, small_edge)
                    if v_ox >= t_ox["threshold"]:
                        ox_quiz_detected = True
                        self.ox_absent_ticks = 0
                        self.log(f"[{time.strftime('%H:%M:%S')}] !!! OX 퀴즈 화면 감지 (target5 발견, 정확도: {v_ox:.2f}) !!!")
                        
                        # [초특급 업그레이드] Chrome DevTools Protocol을 통해 브라우저 메모리 상의 정답을 직접 획득 시도
                        cdp_answer = self._get_answer_from_cdp()
                        choice_to_click = None
                        
                        if cdp_answer is not None:
                            # 콘솔에서 O는 1, X는 2 (혹은 'O', 'X', 또는 '1', '2', true, false)
                            ans_str = str(cdp_answer).strip().lower()
                            if ans_str in ["1", "o", "true"]:
                                choice_to_click = "O"
                                self.log(f"  -> [초대박] 브라우저 메모리(CDP) 분석 성공! 정답은 [O] ({ans_str}) 입니다.")
                            elif ans_str in ["2", "x", "false"]:
                                choice_to_click = "X"
                                self.log(f"  -> [초대박] 브라우저 메모리(CDP) 분석 성공! 정답은 [X] ({ans_str}) 입니다.")
                        
                        if choice_to_click is None:
                            # CDP 비활성화 또는 획득 실패 시, 기존 랜덤 방식에 이전 시도 이력(ox_history)을 반영한 스마트 폴백 적용
                            if self.ox_history.get("in_ox_quiz") and self.ox_history.get("last_attempt"):
                                # 이전 시도가 있었는데도 여전히 OX 화면에 머무른다면 이전 시도가 오답이었음을 의미함
                                prev_attempt = self.ox_history["last_attempt"]
                                choice_to_click = "X" if prev_attempt == "O" else "O"
                                self.ox_history["failed_choice"] = prev_attempt
                                self.log(f"  -> [폴백 스마트 매칭] 이전 시도 [{prev_attempt}]가 오답으로 판단됨 -> 반대 선택지 [{choice_to_click}] 클릭 시도")
                            else:
                                choice_to_click = random.choice(["O", "X"])
                                self.log(f"  -> [폴백] CDP 정답 획득 실패로 무작위 O/X 클릭 시도: [{choice_to_click}]")
                        
                        # OX 퀴즈 상태 기록
                        self.ox_history["in_ox_quiz"] = True
                        self.ox_history["last_attempt"] = choice_to_click
                        
                        # 클릭 타겟 좌표 획득 시도 (1차: 개별 버튼 0.55 완화 임계값 / 2차: layer3_target5 기준 상대적 25% 좌표)
                        click_target = t_o if choice_to_click == "O" else t_x
                        c_val, c_loc, c_th, c_tw = 0, (0, 0), 0, 0
                        
                        if click_target:
                            temp_threshold = click_target["threshold"]
                            click_target["threshold"] = 0.55  # 임시 임계값 완화 적용
                            c_val, c_loc, c_th, c_tw = self._find_target(screen, click_target, gray_screen, edge_screen, small_screen, small_edge)
                            click_target["threshold"] = temp_threshold  # 임계값 원복
                        
                        # 매칭 성공 시 개별 버튼 클릭, 실패 시 layer3_target5 기준 상대적 위치(O는 왼쪽 25%, X는 오른쪽 25%) 클릭
                        clicked = False
                        if c_val >= 0.55:
                            self.log(f"  -> 개별 버튼 [{choice_to_click}] 검출 성공 (정확도: {c_val:.2f})")
                            clicked = self._perform_click(hwnd, click_target, c_loc, c_th, c_tw, c_val)
                        else:
                            self.log(f"  -> 개별 버튼 [{choice_to_click}] 검출 실패. layer3_target5.png 상대 좌표 클릭 수행")
                            # O는 좌측 1/4 지점(중심에서 좌측으로 너비의 1/4만큼 이동), X는 우측 1/4 지점
                            x_offset = -int(tw_ox * 0.25) if choice_to_click == "O" else int(tw_ox * 0.25)
                            fake_target = {
                                "name": f"OX퀴즈 [{choice_to_click}] (상대 좌표)",
                                "img_color": t_ox["img_color"],
                                "click_offset_y": 0
                            }
                            fake_loc = (l_ox[0] + x_offset, l_ox[1])
                            clicked = self._perform_click(hwnd, fake_target, fake_loc, th_ox, tw_ox, v_ox)
                            
                        if clicked:
                            # 클릭 직후 1.2초간 대기 (웹페이지 팝업 및 화면 갱신 유예)
                            time.sleep(1.2)
                            
                            # 클릭 결과로 나타나는 layer2_target2.png (팝업/넘어가기 버튼)를 실시간 초고속 감지하여 마무리 클릭
                            t2 = next((t for t in TARGET_IMAGES if "layer2_target2" in t["path"]), None)
                            t2_done = False
                            if t2:
                                self.log("  -> [실시간 모니터링] 최대 5초 동안 layer2_target2.png(정답/오답 후 넘어가기) 출현을 감시합니다...")
                                start_mon = time.time()
                                while time.time() - start_mon < 5.0:
                                    if not self.is_running: break
                                    mon_screen = capture_window_color(hwnd)
                                    if mon_screen is not None:
                                        mon_gray = cv2.cvtColor(mon_screen, cv2.COLOR_BGR2GRAY)
                                        mon_edge = cv2.Canny(mon_gray, 50, 150)
                                        mon_kernel = np.ones((2, 2), np.uint8)
                                        mon_edge = cv2.dilate(mon_edge, mon_kernel, iterations=1)
                                        mon_small = cv2.resize(mon_screen, (0,0), fx=0.5, fy=0.5)
                                        mon_small_edge = cv2.resize(mon_edge, (0,0), fx=0.5, fy=0.5)
                                        
                                        v2, l2, th2, tw2 = self._find_target(mon_screen, t2, mon_gray, mon_edge, mon_small, mon_small_edge)
                                        if v2 >= t2["threshold"]:
                                            self.log(f"  -> [성공] OX 퀴즈 처리 완료 후 layer2_target2.png 검출! (정확도: {v2:.2f}) 즉시 클릭하고 넘어갑니다.")
                                            if self._perform_click(hwnd, t2, l2, th2, tw2, v2, immediate=True):
                                                t2_done = True
                                                break
                                    time.sleep(0.15)
                                    
                            post_delay = random.uniform(12.0, 17.0)
                            self.log(f"  -> {post_delay:.1f}초 대기 후 다음 주기로...")
                            for _ in range(int(post_delay * 10)):
                                if not self.is_running: break
                                time.sleep(0.1)
                        continue
                
                # 만약 OX 퀴즈 화면이 감지되지 않았다면 부재 틱을 증가시키고 2틱 이상 없으면 상태 완전 초기화
                if not ox_quiz_detected:
                    self.ox_absent_ticks += 1
                    if self.ox_absent_ticks >= 2 and self.ox_history.get("in_ox_quiz", False):
                        self.ox_history = {
                            "last_attempt": None,
                            "failed_choice": None,
                            "in_ox_quiz": False
                        }
                        self.ox_absent_ticks = 0
                        self.log("  -> OX 퀴즈 화면을 완전히 이탈한 것으로 판단하여 OX 상태를 초기화합니다.")

                # --- [특수 로직 3] 선다형 퀴즈 감지 및 랜덤/CDP 대처 (layer4_target3) ---
                t_multi = next((t for t in TARGET_IMAGES if "layer4_target3" in t["path"]), None)
                multi_quiz_detected = False
                if t_multi:
                    v_multi, l_multi, th_multi, tw_multi = self._find_target(screen, t_multi, gray_screen, edge_screen, small_screen, small_edge)
                    if v_multi >= t_multi["threshold"]:
                        multi_quiz_detected = True
                        self.log(f"[{time.strftime('%H:%M:%S')}] !!! 선다형 퀴즈 화면 감지 (정확도: {v_multi:.2f}) !!!")
                        
                        # CDP를 통해 정답 스캔 및 클릭 시도
                        cdp_res = self._solve_multi_choice_via_cdp()
                        
                        ans_num = None
                        is_rand = True
                        
                        if cdp_res and isinstance(cdp_res, dict) and cdp_res.get("success"):
                            ans_val = cdp_res.get("ans")
                            is_rand = cdp_res.get("is_random", True)
                            try:
                                ans_num = int(ans_val)
                            except:
                                pass
                                
                        if ans_num not in [1, 2, 3, 4]:
                            ans_num = random.randint(1, 4)
                            self.log(f"  -> [랜덤 선택] 정답 정보 없음 -> 1,2,3,4 중 무작위로 [{ans_num}]번 선택")
                        else:
                            if is_rand:
                                self.log(f"  -> [CDP 랜덤] 정답 정보 없음 -> 1,2,3,4 중 무작위로 [{ans_num}]번 선택")
                            else:
                                self.log(f"  -> [CDP 정답] 브라우저 메모리 분석 성공! 정답 [{ans_num}]번 자동 선택")
                        
                        # 계산된 좌표에 물리적 백그라운드 클릭 수행
                        if self._perform_multi_choice_click(hwnd, t_multi, l_multi, th_multi, tw_multi, v_multi, ans_num):
                            # 클릭 후 1.5초 대기
                            time.sleep(1.5)
                            
                            # 클릭 결과로 나타나는 layer2_target2.png (팝업/넘어가기) 실시간 초고속 감지
                            t2 = next((t for t in TARGET_IMAGES if "layer2_target2" in t["path"]), None)
                            t2_done = False
                            if t2:
                                self.log("  -> [실시간 모니터링] 최대 5초 동안 layer2_target2.png(정답/오답 후 넘어가기) 출현을 감시합니다...")
                                start_mon = time.time()
                                while time.time() - start_mon < 5.0:
                                    if not self.is_running: break
                                    mon_screen = capture_window_color(hwnd)
                                    if mon_screen is not None:
                                        mon_gray = cv2.cvtColor(mon_screen, cv2.COLOR_BGR2GRAY)
                                        mon_edge = cv2.Canny(mon_gray, 50, 150)
                                        mon_kernel = np.ones((2, 2), np.uint8)
                                        mon_edge = cv2.dilate(mon_edge, mon_kernel, iterations=1)
                                        mon_small = cv2.resize(mon_screen, (0,0), fx=0.5, fy=0.5)
                                        mon_small_edge = cv2.resize(mon_edge, (0,0), fx=0.5, fy=0.5)
                                        
                                        v2, l2, th2, tw2 = self._find_target(mon_screen, t2, mon_gray, mon_edge, mon_small, mon_small_edge)
                                        if v2 >= t2["threshold"]:
                                            self.log(f"  -> [성공] 선다형 퀴즈 처리 완료 후 layer2_target2.png 검출! (정확도: {v2:.2f}) 즉시 클릭하고 넘어갑니다.")
                                            if self._perform_click(hwnd, t2, l2, th2, tw2, v2, immediate=True):
                                                t2_done = True
                                                break
                                    time.sleep(0.15)
                                    
                        post_delay = random.uniform(12.0, 17.0)
                        self.log(f"  -> {post_delay:.1f}초 대기 후 다음 주기로...")
                        for _ in range(int(post_delay * 10)):
                            if not self.is_running: break
                            time.sleep(0.1)
                        continue

                # --- 일반 타겟 검사 (Layer 3 이상) ---
                found_any = False
                best_match_val = 0
                best_match_name = "없음"
                
                for target in TARGET_IMAGES:
                    # 이미 처리한 타겟 및 OX 퀴즈, 선다형 퀴즈 개별 타겟은 건너뜀
                    if any(x in target["path"] for x in ["layer1_target6", "layer1_target7", "layer2_target3", "layer2_target4", "layer3_target5", "layer4_target1", "layer4_target2", "layer4_target3", "layer3_target3", "layer4_target4", "layer4_target5", "layer4_target6", "layer4_target7"]):
                        continue
                        
                    max_val, max_loc, best_th, best_tw = self._find_target(screen, target, gray_screen, edge_screen, small_screen, small_edge)
                    
                    if max_val > best_match_val:
                        best_match_val = max_val
                        best_match_name = target["name"]
                    
                    if max_val >= (target["threshold"] - 0.03):
                        self.log(f"  -> [탐색] {target['name']} 후보 확인 (정확도: {max_val:.2f}) - 정밀 검사 중...")
                        win_x, win_y = max_loc[0] + best_tw // 2, max_loc[1] + best_th // 2
                        rect = win32gui.GetWindowRect(hwnd)
                        cp = win32gui.ScreenToClient(hwnd, (rect[0] + win_x, rect[1] + win_y))
                        lParam = win32api.MAKELONG(cp[0], cp[1])
                        win32gui.PostMessage(hwnd, win32con.WM_SETCURSOR, hwnd, win32api.MAKELONG(win32con.HTCLIENT, win32con.WM_MOUSEMOVE))
                        win32gui.PostMessage(hwnd, win32con.WM_MOUSEMOVE, 0, lParam)
                        
                        time.sleep(1.2)
                        new_screen = capture_window_color(hwnd)
                        if new_screen is not None:
                            screen = new_screen
                            g_screen = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
                            e_screen = cv2.Canny(g_screen, 50, 150)
                            
                            # 정밀 검증 시에도 엣지 보강 적용
                            kernel = np.ones((2, 2), np.uint8)
                            e_screen = cv2.dilate(e_screen, kernel, iterations=1)
                            
                            s_screen = cv2.resize(screen, (0,0), fx=0.5, fy=0.5)
                            s_edge = cv2.resize(e_screen, (0,0), fx=0.5, fy=0.5)
                            max_val, max_loc, best_th, best_tw = self._find_target(screen, target, g_screen, e_screen, s_screen, s_edge)
                        
                        if max_val >= target["threshold"]:
                            found_any = True
                            if self._perform_click(hwnd, target, max_loc, best_th, best_tw, max_val):
                                # 다른 버튼 클릭 시 OX 퀴즈 히스토리 리셋 (화면 이동 등으로 판단)
                                self.ox_history = {
                                    "last_attempt": None,
                                    "failed_choice": None,
                                    "in_ox_quiz": False
                                }
                                self.ox_absent_ticks = 0
                                
                                # 일반 대기 시간 설정
                                post_delay = random.uniform(12.0, 17.0)
                                self.log(f"  -> {post_delay:.1f}초 대기 중...")
                                for _ in range(int(post_delay * 10)):
                                    if not self.is_running: break
                                    time.sleep(0.1)
                            break 
                        else:
                            self.log(f"  -> [취소] 정밀 검사 결과 기준 미달 (최종 정확도: {max_val:.2f})")
                
                if not found_any:
                    self.log(f"  (검사 완료: 발견된 버튼 없음. 최고 정확도: {best_match_name} {best_match_val:.2f})")
                
                # 다음 검사까지 랜덤 대기 (10 ~ 32초)
                wait_sec = random.randint(10, 32)
                self.log(f"[{time.strftime('%H:%M:%S')}] --- {wait_sec}초 대기 후 다음 검사를 진행합니다... ---")
                for _ in range(wait_sec * 10):
                    if not self.is_running: break
                    time.sleep(0.1)
                    
            except Exception as e:
                self.log(f"실행 중 오류 발생: {e}")
                time.sleep(5.0)

if __name__ == "__main__":
    root = tk.Tk()
    app = GgomClickApp(root)
    root.mainloop()
