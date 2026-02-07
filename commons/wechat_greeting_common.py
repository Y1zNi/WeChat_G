import time
import subprocess
import platform  # 添加平台导入
import os
import glob
from typing import Union, List, Optional, Dict, Any, Tuple
import pyautogui
from RPA.Desktop import Desktop
from RPA.Images import Images
import psutil
import numpy as np

# Windows 特定导入
import win32gui
import win32con
import win32process
import ctypes
import uiautomation as auto

# 平台检测
PLATFORM = platform.system().lower()

# 平台判断
IS_WIN = PLATFORM == "windows"
IS_MAC = PLATFORM == "darwin"

# 应用窗口配置
APP_CONFIGS = {
    'WeChat': {
        'process_names': ['wechat', '微信', 'weixin'],
        'main_classes': ['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
        'title_keywords': ['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
        'blacklisted_classes': ['Chrome_WidgetWin'],
        'min_size': (0, 0)
    },
    'Chrome': {
        'process_names': ['chrome', 'chromium'],
        'main_classes': ['Chrome_WidgetWin_1', 'Chrome_WidgetWin_0'],
        'title_keywords': ['Chrome', 'Google Chrome'],
        'blacklisted_classes': [],
        'min_size': (400, 300)
    },
}



class WindowManager:
    """窗口管理器：负责窗口查找、评分、激活等操作"""

    def _get_process_pids(self, keywords: list[str], exclude_keywords: list[str] = None) -> list[int]:
        """获取匹配关键词的进程PID列表"""
        pids = []
        exclude_keywords = [k.lower() for k in (exclude_keywords or [])]
        keywords = [k.lower() for k in keywords]

        for proc in psutil.process_iter(['pid', 'name']):
            try:
                proc_name = proc.info['name'].lower()
                if any(k in proc_name for k in keywords):
                    if not any(ek in proc_name for ek in exclude_keywords):
                        pids.append(proc.info['pid'])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return pids

    def _calculate_window_score(self, hwnd: int, title: str, class_name: str, width: int, height: int,
                              process_name: str, target_pids: list[int], main_classes: list[str] = None,
                              title_keywords: list[str] = None, blacklisted_classes: list[str] = None,
                              min_size: tuple[int, int] = (0, 0)) -> int:
        """通用窗口评分函数（Windows专用）"""
        score = 0

        # 预处理参数，确保即便传入 None 也能正常循环
        main_classes = [c.lower() for c in (main_classes or [])]
        title_keywords = [k.lower() for k in (title_keywords or [])]
        blacklisted_classes = [bc.lower() for bc in (blacklisted_classes or [])]

        # 1. 一票否决：黑名单类名 (只要匹配前缀就排除)
        if any(class_name.lower().startswith(bc) for bc in blacklisted_classes):
            return 0

        # 2. 身份验证：进程 PID 匹配
        is_target_process = False
        try:
            _, window_pid = win32process.GetWindowThreadProcessId(hwnd)
            if window_pid in target_pids:
                is_target_process = True
                score += 10
                # 进程名匹配加分
                if any(k in process_name.lower() for k in title_keywords):
                    score += 2
        except:
            pass

        # 3. 身份验证：类名匹配
        is_target_class = any(c in class_name.lower() for c in main_classes)
        if is_target_class:
            if not is_target_process:
                score += 8  # 仅类名匹配
            else:
                score += 2  # 双重匹配奖励

        # 4. 核心校验：如果既不是目标进程，也不符合目标类名，直接判定为 0 分
        if not is_target_process and not is_target_class:
            return 0

        # 5. 受限加分：标题关键词
        if any(k in title.lower() for k in title_keywords):
            score += 5

        # 6. 受限加分：尺寸阈值
        min_w, min_h = min_size
        if width >= min_w and height >= min_h:
            score += 3

        # 7. 受限加分：面积加分 (上限5分)
        # 计算公式：面积 / 100,000，最高 5 分
        area_bonus = min((width * height) // 100000, 5)
        score += area_bonus

        return score

    def find_windows_by_features(self,
                                process_names: list[str] = None,
                                exclude_keywords: list[str] = None,
                                main_classes: list[str] = None,
                                title_keywords: list[str] = None,
                                blacklisted_classes: list[str] = None,
                                min_size: tuple[int, int] = (0, 0)) -> list[tuple[int, str, int]]:
        """通用窗口查找函数（Windows专用）"""
        candidates: list[tuple[int, str, int]] = []

        # 1. 获取目标进程PID列表
        target_pids = self._get_process_pids(
            keywords=process_names,
            exclude_keywords=exclude_keywords
        )

        if not target_pids:
            print(f"DEBUG: 未找到匹配进程 {process_names}, 排除项: {exclude_keywords}")
            return []

        def enum_callback(hwnd: int, _) -> bool:
            # 1. 基础过滤：只看可见窗口且必须有标题
            if not win32gui.IsWindowVisible(hwnd):
                return True

            title = win32gui.GetWindowText(hwnd)
            if not title:
                return True

            try:
                # 2. 提取窗口元数据
                class_name = win32gui.GetClassName(hwnd)
                rect = win32gui.GetWindowRect(hwnd)
                width, height = rect[2] - rect[0], rect[3] - rect[1]

                # 3. 提取进程名
                process_name = ""
                try:
                    _, pid = win32process.GetWindowThreadProcessId(hwnd)
                    proc = psutil.Process(pid)
                    process_name = proc.name().lower()
                except:
                    pass

                # 4. 调用评分函数
                score = self._calculate_window_score(
                    hwnd=hwnd, title=title, class_name=class_name, width=width, height=height,
                    process_name=process_name, target_pids=target_pids, main_classes=main_classes,
                    title_keywords=title_keywords, blacklisted_classes=blacklisted_classes, min_size=min_size
                )

                if score > 0:
                    candidates.append((hwnd, title, score))

            except Exception:
                # 兜底：如果无法获取详细信息，尝试仅根据标题做模糊匹配
                if title_keywords and any(k.lower() in title.lower() for k in title_keywords):
                    candidates.append((hwnd, title, 1))

            return True

        # 执行枚举
        win32gui.EnumWindows(enum_callback, None)

        # 按评分降序排列
        candidates.sort(key=lambda x: x[2], reverse=True)
        return candidates

    def force_activate_window(self, hwnd: int, title: str = "") -> bool:
        """通用强行激活并置顶窗口（Windows 专用）"""
        try:
            # 1. 绕过焦点限制：模拟一个静默的 Alt 键信号
            # Windows 为了用户体验，通常禁止后台程序强行夺取焦点。
            # 模拟 Alt 键可以让系统认为当前存在用户交互，从而允许焦点转移。
            VK_MENU = 0x12
            KEYEVENTF_KEYUP = 0x0002

            ctypes.windll.user32.keybd_event(VK_MENU, 0, 0, 0)
            ctypes.windll.user32.keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0)

            # 2. 激活三部曲 (Standard Window Activation Sequence)
            # SW_SHOW: 显示窗口
            win32gui.ShowWindow(hwnd, win32con.SW_SHOW)
            # SW_RESTORE: 即使窗口被最小化了，也会将其恢复到原始大小和位置
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            # 强行设置到前台
            win32gui.SetForegroundWindow(hwnd)

            # 3. 缓冲等待：给 Windows 窗口管理器处理动画和重绘的时间
            time.sleep(0.5)

            # 使用统一日志接口，不再硬编码"微信"
            print(f"✓ 已激活窗口: '{title}'" if title else "✓ 窗口已激活")

            return True
        except Exception as e:
            print(f"激活窗口失败 (HWND: {hwnd}): {e}")
            return False

    def minimize_application(self, app_name: str) -> bool:
        """
        缩小指定应用的窗口（跨平台）
        
        Args:
            app_name: 应用程序名称 ('WeChat', 'Chrome' 等)
        
        Returns:
            bool: 是否成功缩小窗口
        """
        if IS_WIN:
            return self._minimize_windows_app(app_name)
        elif IS_MAC:
            return self._minimize_macos_app(app_name)
        else:
            print(f"不支持的平台: {PLATFORM}")
            return False

    def _minimize_windows_app(self, app_name: str) -> bool:
        """Windows平台缩小应用窗口"""
        try:
            # 获取应用配置
            app_config = APP_CONFIGS.get(app_name, {
                'process_names': [app_name.lower()],
                'main_classes': [f'{app_name}MainWnd'],
                'title_keywords': [app_name],
                'blacklisted_classes': [],
                'min_size': (0, 0)
            })
            
            # 查找窗口
            candidates = self.find_windows_by_features(**app_config)
            if not candidates:
                print(f"✗ 未找到 {app_name} 窗口")
                return False
            
            # 缩小第一个匹配的窗口
            hwnd, title, _ = candidates[0]
            
            # 检查窗口是否存在
            if not win32gui.IsWindow(hwnd):
                print(f"✗ 窗口句柄无效: {hwnd}")
                return False
            
            # 缩小窗口
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            time.sleep(0.2)  # 等待窗口动画完成
            
            print(f"✓ 已缩小窗口: '{title}'")
            return True
            
        except Exception as e:
            print(f"缩小 {app_name} 窗口失败: {e}")
            return False

    def _minimize_macos_app(self, app_name: str) -> bool:
        """macOS平台缩小应用窗口"""
        try:
            # 转义特殊字符防止注入攻击
            safe_app_name = app_name.replace('"', '\\"').replace('$', '\\$')
            
            # 使用 AppleScript 缩小窗口
            script = f'''
            tell application "System Events"
                tell process "{safe_app_name}"
                    if exists window 1 then
                        set minimized of window 1 to true
                        return true
                    end if
                end tell
            end tell
            '''
            
            result = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                print(f"✓ 已缩小 {app_name} 窗口")
                return True
            else:
                print(f"✗ 缩小 {app_name} 窗口失败: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            print(f"缩小 {app_name} 窗口超时")
            return False
        except Exception as e:
            print(f"缩小 {app_name} 窗口失败: {e}")
            return False

    def _activate_windows_app_once(self, app_name: str) -> bool:
        """Windows平台单次应用激活"""
        print(f"尝试激活应用窗口 (平台: Windows, 应用: {app_name})")

        try:
            # 获取应用配置
            app_config = APP_CONFIGS.get(app_name, {
                'process_names': [app_name.lower()],
                'main_classes': [f'{app_name}MainWnd'],
                'title_keywords': [app_name],
                'blacklisted_classes': [],
                'min_size': (0, 0)
            })

            # 方法1: 通过评分机制查找最佳窗口
            candidates = self.find_windows_by_features(**app_config)
            if candidates:
                hwnd, title, score = candidates[0]
                if self.force_activate_window(hwnd, title):
                    return True

            # 方法2: 从托盘唤醒后重新查找（仅对微信等支持托盘的应用）
            if app_name.lower() in ['wechat', '微信', 'weixin']:
                input_manager.press_shortcut("ctrl+alt+w", f"唤醒{app_name}窗口")
                time.sleep(0.5)
                candidates = self.find_windows_by_features(**app_config)
                if candidates:
                    hwnd, title, _ = candidates[0]
                    print(f"托盘唤醒后找到窗口: '{title}'")
                    if self.force_activate_window(hwnd, title):
                        return True

        except Exception as e:
            print(f"激活应用窗口失败: {e}")
            return False

        return False

    def _activate_macos_app_once(self, app_name: str) -> bool:
        """macOS平台单次应用激活"""
        print(f"尝试激活应用 (平台: macOS, 应用: {app_name})")

        try:
            # 检查应用进程是否在运行
            result = subprocess.run(
                ["pgrep", "-f", app_name],
                capture_output=True,
                text=True,
                timeout=2
            )

            if result.returncode == 0:
                # 应用已在运行，激活窗口
                subprocess.run(
                    ["osascript", "-e", f'tell application "{app_name}" to activate'],
                    check=True,
                    timeout=2
                )
                time.sleep(1)
                print(f"✓ 已激活{app_name}窗口")
                return True

            # 应用未运行，启动应用
            print(f"{app_name}未运行，正在启动...")

            subprocess.run(
                ["open", "-a", app_name],
                check=True,
                timeout=5
            )
            time.sleep(3)  # 等待应用启动

            subprocess.run(
                ["osascript", "-e", f'tell application "{app_name}" to activate'],
                check=True,
                timeout=2
            )
            time.sleep(1)
            print(f"✓ 已启动并激活{app_name}窗口")
            return True

        except subprocess.TimeoutExpired:
            print(f"启动/激活{app_name}超时")
            return False
        except subprocess.CalledProcessError as e:
            print(f"启动/激活{app_name}失败: {e}")
            return False
        except Exception as e:
            print(f"macOS {app_name}检查/启动失败: {e}")
            return False

    def activate_application(self, app_name: str) -> bool:
        """
        单次激活应用程序（不包含重试逻辑）

        Args:
            app_name: 应用程序名称 ('WeChat', 'Chrome', 'Safari' 等)

        Returns:
            bool: 是否成功激活应用程序
        """
        if IS_WIN:
            return self._activate_windows_app_once(app_name)
        elif IS_MAC:
            return self._activate_macos_app_once(app_name)
        else:
            print(f"不支持的平台: {PLATFORM}")
            return False

    def get_window_region_by_id(self, win_hwnd: Optional[int], mac_app_name: Optional[str]) -> Optional[Dict]:
        """
        【极简坐标提取】不负责搜索，只负责根据传入的标识符获取物理坐标。

        :param win_hwnd: Windows 的窗口句柄 (由外部 search_windows 得到)
        :param mac_app_name: macOS 的应用进程名
        """
        try:
            # --- 1. Windows 分流 ---
            if IS_WIN:
                if not isinstance(win_hwnd, int):
                    return None

                import win32gui
                if win32gui.IsWindow(win_hwnd):
                    left, top, right, bottom = win32gui.GetWindowRect(win_hwnd)
                    return {
                        'left': left, 'top': top, 'right': right, 'bottom': bottom,
                        'width': right - left, 'height': bottom - top,
                        'hwnd': win_hwnd
                    }

            # --- 2. macOS 分流 ---
            elif IS_MAC:
                if not mac_app_name:
                    return None

                import subprocess
                # 转义特殊字符防止注入攻击
                safe_app_name = mac_app_name.replace('"', '\\"').replace('$', '\\$')
                script = f'''
                tell application "System Events"
                    tell process "{safe_app_name}"
                        if exists window 1 then
                            set windowPos to position of window 1
                            set windowSize to size of window 1
                            return (item 1 of windowPos) & "," & (item 2 of windowPos) & "," & (item 1 of windowSize) & "," & (item 2 of windowSize)
                        end if
                    end tell
                end tell
                '''
                result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5)

                if result.returncode == 0 and result.stdout.strip():
                    p = [int(x.strip()) for x in result.stdout.strip().split(",")]
                    return {
                        'left': p[0], 'top': p[1], 'right': p[0]+p[2], 'bottom': p[1]+p[3],
                        'width': p[2], 'height': p[3],
                        'hwnd': None
                    }

        except Exception as e:
            print(f"提取坐标失败: {e}")

        return None


class InputManager:
    """输入管理器：负责键盘输入、快捷键、文本粘贴等操作"""

    def press_shortcut(self, keys_combo: str, description: str = "", wait: float = 0.5) -> bool:
        """通用快捷键执行器"""
        modifier = 'command' if IS_MAC else 'ctrl'
        normalized_combo = keys_combo.lower().replace('ctrl+', f'{modifier}+')
        keys_list = normalized_combo.split('+')

        print(f"快捷键操作 [{description}]: {normalized_combo}")

        # 1: PyAutoGUI
        try:
            if len(keys_list) > 1:
                pyautogui.hotkey(*keys_list)
            else:
                pyautogui.press(keys_list[0])
            time.sleep(wait)
            return True
        except Exception as e:
            print(f"  - PyAutoGUI 失败: {str(e)[:30]}")

        # 2: RPA.Desktop（延迟实例化）
        try:
            desktop = image_manager._get_desktop_instance()
            if desktop is None:
                print(f"  - RPA Desktop 实例获取失败")
                return False

            desktop.press_keys(*keys_list)
            time.sleep(wait)
            return True
        except Exception as e:
            print(f"  - RPA 失败: {str(e)[:30]}")

        # 3:最终保底: AppleScript
        if IS_MAC:
            try:
                # 如果是单个键如 enter，AppleScript 用 key code 或 keystroke
                if keys_combo.lower() == 'enter':
                    cmd = 'tell application "System Events" to key code 36'
                else:
                    # 处理组合键，如 command + f
                    main_key = keys_list[-1]
                    cmd = f'tell application "System Events" to keystroke "{main_key}" using command down'

                subprocess.run(["osascript", "-e", cmd], check=True, timeout=2)
                time.sleep(wait)
                return True
            except Exception as e:
                print(f"  - AppleScript 失败: {str(e)[:30]}")

        return False

    def type_text_generic(self, text: str, description: str = "", wait: float = 0.5) -> bool:
        """全平台通用文本输入封装"""
        print(f"正在输入 [{description}]: {text}")

        try:
            # 1. 尝试引擎: PyAutoGUI
            pyautogui.write(text, interval=0.01)
            time.sleep(wait)
            return True
        except Exception as e:
            print(f"  - PyAutoGUI 输入失败: {str(e)[:30]}")

        try:
            # 2. 尝试引擎: RPA.Desktop（延迟实例化）
            desktop = image_manager._get_desktop_instance()
            if desktop is None:
                print(f"  - RPA Desktop 实例获取失败")
                return False

            # RPA 的 type_text 在处理特殊字符和长文本时相对稳定
            desktop.type_text(text)
            time.sleep(wait)
            return True
        except Exception as e:
            print(f"  - RPA.Desktop 输入失败: {str(e)[:30]}")

        # 3. 针对 macOS 的最终保底: AppleScript
        if IS_MAC:
            try:
                # 使用 AppleScript 发送 keystroke
                script = f'tell application "System Events" to keystroke "{text}"'
                subprocess.run(["osascript", "-e", script], check=True, timeout=5)
                time.sleep(wait)
                return True
            except Exception as e:
                print(f"  - AppleScript 输入失败: {str(e)[:30]}")

        return False

    def paste_message_to_field(self, message: str) -> bool:
        """将文字通过剪贴板安全地填入当前焦点框"""
        try:
            import pyperclip

            # 保存旧的剪贴板内容
            old_clipboard = pyperclip.paste()

            try:
                # 复制新内容到剪贴板
                pyperclip.copy(message)
                time.sleep(0.2)

                # 调用封装好的粘贴快捷键
                self.press_shortcut("ctrl+v", "粘贴消息内容")
                return True

            finally:
                # 恢复剪贴板原内容
                if old_clipboard:
                    pyperclip.copy(old_clipboard)

        except Exception as e:
            print(f"剪贴板输入失败: {e}")
            return False

    def click_at(self, x: int, y: int, click_type: str = "single",
                 click_offset: tuple = (0, 0), target_name: str = "target") -> bool:
        """在指定坐标位置执行点击操作"""
        try:
            # 计算最终点击坐标
            click_x = x + click_offset[0]
            click_y = y + click_offset[1]

            # 1. 首先尝试 pyautogui
            print(f"尝试使用 pyautogui 点击{target_name}...")
            try:
                if click_type == "double":
                    pyautogui.doubleClick(click_x, click_y)
                    print(f"✓ pyautogui 双击{target_name}成功: ({click_x}, {click_y})")
                elif click_type == "right":
                    pyautogui.rightClick(click_x, click_y)
                    print(f"✓ pyautogui 右键点击{target_name}成功: ({click_x}, {click_y})")
                else:  # "single" 或其他
                    pyautogui.click(click_x, click_y)
                    print(f"✓ pyautogui 点击{target_name}成功: ({click_x}, {click_y})")

                time.sleep(1.0)
                return True
            except Exception as e:
                print(f"pyautogui 点击失败: {e}")

            # 2. 然后尝试 RPA
            print(f"尝试使用 RPA 点击{target_name}...")
            try:
                desktop = image_manager._get_desktop_instance()
                if desktop is None:
                    print(f"RPA Desktop 实例获取失败")
                    raise Exception("RPA Desktop not available")

                if click_type == "double":
                    desktop.click(click_x, click_y)
                    time.sleep(0.1)
                    desktop.click(click_x, click_y)  # RPA模拟双击
                    print(f"✓ RPA 双击{target_name}成功: ({click_x}, {click_y})")
                elif click_type == "right":
                    desktop.right_click(click_x, click_y)
                    print(f"✓ RPA 右键点击{target_name}成功: ({click_x}, {click_y})")
                else:  # "single" 或其他
                    desktop.click(click_x, click_y)
                    print(f"✓ RPA 点击{target_name}成功: ({click_x}, {click_y})")

                time.sleep(1.0)
                return True
            except Exception as e:
                print(f"RPA 点击失败: {e}")

            # 3. 如果是 macOS，最后尝试 AppleScript 几何点击
            if IS_MAC:
                print(f"尝试使用 AppleScript 几何点击{target_name}...")
                try:
                    # 使用 AppleScript 进行精确点击
                    script = f'''
                    tell application "System Events"
                        click at {{{click_x}, {click_y}}}
                    end tell
                    '''
                    subprocess.run(
                        ["osascript", "-e", script],
                        check=True,
                        timeout=5
                    )
                    print(f"✓ AppleScript 点击{target_name}成功: ({click_x}, {click_y})")
                    time.sleep(1.0)
                    return True
                except Exception as e:
                    print(f"AppleScript 几何点击失败: {e}")

            print(f"所有方法都无法点击{target_name}")
            return False

        except Exception as e:
            print(f"坐标点击{target_name}失败: {e}")
            return False


class ImageManager:
    """图像管理器：负责图像识别、定位、点击等操作"""

    def __init__(self):
        self._images_instance = None
        self._desktop_instance = None
        self._template_cache = {}  # 模板路径缓存：{image_path: [模板文件列表]}
        
        # ✅ OCR API 配置
        self.ocr_api_url = "https://ocr.santi.ren/ocr/predict"
        self.ocr_api_timeout = 30  # API 超时时间（秒）

    def _get_images_instance(self):
        """延迟获取 Images 实例，避免不必要的资源占用"""
        if self._images_instance is None:
            try:
                self._images_instance = Images()
                print("✓ Images 实例创建成功")
            except Exception as e:
                print(f"✗ Images 实例创建失败: {e}")
                return None
        return self._images_instance

    def _get_desktop_instance(self):
        """延迟获取 Desktop 实例，避免重复创建"""
        if self._desktop_instance is None:
            try:
                self._desktop_instance = Desktop()
                print("✓ Desktop 实例创建成功")
            except Exception as e:
                print(f"✗ Desktop 实例创建失败: {e}")
                return None
        return self._desktop_instance

    def take_screenshot(self):
        """
        获取屏幕截图
        
        Returns:
            截图对象（PIL Image），失败返回 None
        """
        try:
            desktop = self._get_desktop_instance()
            if desktop is None:
                print("⚠️ 无法获取 Desktop 实例，无法获取截图")
                return None
            screenshot = desktop.take_screenshot()
            return screenshot
        except Exception as e:
            print(f"✗ 获取截图失败: {e}")
            return None



    def find_image(self, image_path: str, target_name: str, region: tuple = None, screenshot=None,
                   confidence_threshold: float | List[float] = 0.8,
                   tolerance: float | List[float] = 0.3) -> Optional[Dict[str, int]]:
        """
        通用图像定位函数，只返回坐标不执行点击动作
        
        支持多模板匹配和性能优化：
        - 如果传入的是文件夹路径，自动获取该目录下所有的图片文件
        - 使用缓存机制避免重复扫描文件夹
        - 成功匹配的模板会被优先尝试（移到列表第一位）
        - 如果传入了 screenshot：OpenCV 在截图上匹配 → RPA.Images 备选
        - 如果未传入 screenshot：自动截图 → pyautogui 匹配 → RPA.Images 备选
        
        Args:
            image_path: 图片路径或文件夹路径
            target_name: 识别目标名称，用于日志输出
            region: 搜索区域 (left, top, width, height)
            screenshot: 外部传入的截图对象（可选，用于避免重复截图）
            confidence_threshold: PyAutoGUI/OpenCV 置信度阈值
            tolerance: RPA.Images 容差阈值
        
        Returns:
            包含位置信息的字典，找不到返回 None
        """
        try:
            # 0. 使用外部传入的截图（如果有）
            current_img = screenshot
            
            # 1. 获取或构建模板路径列表（使用缓存机制）
            cache_key = os.path.normpath(os.path.abspath(image_path))
            
            if cache_key not in self._template_cache:
                # 缓存未命中，需要扫描
                if os.path.isdir(image_path):
                    # 是文件夹，获取所有图片文件（支持 .png, .PNG, .jpg, .jpeg, .JPG, .JPEG）
                    files = os.listdir(image_path)
                    image_paths = [
                        os.path.join(image_path, f) 
                        for f in files 
                        if f.lower().endswith(('.png', '.jpg', '.jpeg'))
                    ]
                    if image_paths:
                        # 按文件名排序，确保顺序一致
                        image_paths = sorted(image_paths)
                        self._template_cache[cache_key] = image_paths.copy()
                        print(f"📁 检测到文件夹路径，找到 {len(image_paths)} 个模板图片，已缓存")
                    else:
                        print(f"⚠️  文件夹 {image_path} 中没有找到图片文件（支持 .png, .jpg, .jpeg）")
                        return None
                else:
                    # 是单个文件路径
                    if not os.path.exists(image_path):
                        print(f"⚠️  图片文件不存在: {image_path}")
                        return None
                    # 单个文件也存入缓存列表，统一处理
                    self._template_cache[cache_key] = [image_path]
            else:
                # 缓存命中，直接使用（使用 copy 避免修改原列表）
                image_paths = self._template_cache[cache_key].copy()
                if len(image_paths) > 1:
                    print(f"📁 使用缓存，找到 {len(image_paths)} 个模板图片")
            
            # 2. 如果传入了截图，使用 OpenCV + RPA.Images 双重匹配（都在截图上）
            if current_img is not None:
                print(f"  ✅ 收到外部截图: type={type(current_img).__name__}")
                
                # 如果是字符串路径，先转换为 PIL Image
                if isinstance(current_img, str):
                    from PIL import Image
                    try:
                        current_img = Image.open(current_img)
                        print(f"  📂 将路径转换为 PIL Image: {current_img.size}")
                    except Exception as e:
                        print(f"  ❌ 打开图片失败: {e}")
                        return None
                
                # 检测 OpenCV 可用性
                has_opencv = False
                try:
                    import cv2
                    import numpy as np
                    from PIL import Image
                    has_opencv = True
                    print(f"  ✅ OpenCV 可用")
                except ImportError as e:
                    has_opencv = False
                    print(f"  ❌ OpenCV 不可用: {e}")
                
                # 按顺序遍历模板图片
                successful_template_index = None
                successful_template_path = None
                
                for idx, img_path in enumerate(image_paths):
                    print(f"🔍 尝试匹配模板: {os.path.basename(img_path)}")
                    
                    # 2.1 优先使用 OpenCV 在截图上匹配（准确率高）
                    if has_opencv:
                        print(f"  🎯 使用 OpenCV 进行匹配...")
                        # 处理置信度参数
                        if isinstance(confidence_threshold, list):
                            confidence_values = confidence_threshold
                        else:
                            confidence_values = [0.8, 0.7, 0.6]
                        
                        for confidence in confidence_values:
                            try:
                                # 读取模板图片（支持中文路径）
                                template_array = np.fromfile(img_path, dtype=np.uint8)
                                template = cv2.imdecode(template_array, cv2.IMREAD_COLOR)
                                if template is None:
                                    continue
                                
                                # 转换截图为 numpy array (BGR 格式)
                                if isinstance(current_img, Image.Image):
                                    screenshot_cv = cv2.cvtColor(np.array(current_img), cv2.COLOR_RGB2BGR)
                                elif isinstance(current_img, np.ndarray):
                                    screenshot_cv = current_img
                                else:
                                    print(f"  ⚠️ 不支持的截图格式: {type(current_img)}")
                                    break  # 不支持的格式，跳到 RPA.Images
                                
                                # 如果指定了 region，裁剪截图
                                if region:
                                    left, top, width, height = region
                                    print(f"  🔪 裁剪截图: region=({left}, {top}, {width}, {height}), 原始尺寸={screenshot_cv.shape[:2]}")
                                    screenshot_cv = screenshot_cv[top:top+height, left:left+width]
                                    print(f"  ✂️ 裁剪后尺寸: {screenshot_cv.shape[:2]}, 模板尺寸: {template.shape[:2]}")
                                    offset_x, offset_y = left, top
                                else:
                                    offset_x, offset_y = 0, 0
                                
                                # OpenCV 模板匹配
                                result = cv2.matchTemplate(screenshot_cv, template, cv2.TM_CCOEFF_NORMED)
                                min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
                                
                                # 调试日志：显示匹配度
                                print(f"  📊 OpenCV 匹配度: {max_val:.4f} (阈值: {confidence})")
                                
                                # 检查置信度
                                if max_val >= confidence:
                                    template_h, template_w = template.shape[:2]
                                    match_x, match_y = max_loc
                                    
                                    l = match_x + offset_x
                                    t = match_y + offset_y
                                    w = template_w
                                    h = template_h
                                    
                                    print(f"✓ OpenCV 定位{target_name}成功 (模板: {os.path.basename(img_path)}, 置信度: {max_val:.2f}): ({l}, {t}, {w}, {h})")
                                    
                                    # 记录成功的模板
                                    successful_template_index = idx
                                    successful_template_path = img_path
                                    
                                    result_dict = {
                                        "left": int(l), "top": int(t), 
                                        "width": int(w), "height": int(h),
                                        "x": int(l + w // 2),
                                        "y": int(t + h // 2)
                                    }
                                    
                                    # 性能优化：将成功模板移到缓存列表第一位
                                    if successful_template_index is not None and successful_template_index > 0:
                                        cached_list = self._template_cache[cache_key]
                                        cached_list.insert(0, cached_list.pop(successful_template_index))
                                        print(f"⚡ 成功模板已置顶，下次将优先尝试: {os.path.basename(successful_template_path)}")
                                    
                                    return result_dict
                            except Exception as e:
                                # OpenCV 匹配失败，继续尝试下一个置信度或模板
                                print(f"  ⚠️ OpenCV 匹配异常 (置信度 {confidence}): {type(e).__name__}: {e}")
                                continue
                    
                    # 2.2 如果 OpenCV 不可用或匹配失败，使用 RPA.Images 在截图上匹配
                    images = self._get_images_instance()
                    if images is None:
                        continue  # 尝试下一个模板
                    
                    # 处理容差参数
                    if isinstance(tolerance, list):
                        tolerance_values = tolerance
                    else:
                        tolerance_values = [0.2, 0.3, 0.4]
                    
                    for tol in tolerance_values:
                        try:
                            results = images.find_template_in_image(current_img, img_path, tolerance=tol)
                        except TypeError:
                            try:
                                results = images.find_template_in_image(current_img, img_path)
                            except Exception:
                                results = None
                        
                        if results and len(results) > 0:
                            result = results[0]
                            match_left = result.left if hasattr(result, 'left') else (result[0] if isinstance(result, (list, tuple)) else 0)
                            match_top = result.top if hasattr(result, 'top') else (result[1] if isinstance(result, (list, tuple)) else 0)
                            
                            icon_width = getattr(result, 'width', None)
                            icon_height = getattr(result, 'height', None)
                            
                            if icon_width and icon_height:
                                l, t, w, h = match_left, match_top, icon_width, icon_height
                            else:
                                l, t, w, h = match_left, match_top, 40, 40
                            
                            print(f"✓ RPA.Images 定位{target_name}成功 (模板: {os.path.basename(img_path)}): ({l}, {t}, {w}, {h})")
                            
                            # 记录成功的模板
                            successful_template_index = idx
                            successful_template_path = img_path
                            
                            result_dict = {
                                "left": int(l), "top": int(t), "width": int(w), "height": int(h),
                                "x": int(l + w // 2),
                                "y": int(t + h // 2)
                            }
                            
                            # 性能优化：将成功模板移到缓存列表第一位
                            if successful_template_index is not None and successful_template_index > 0:
                                cached_list = self._template_cache[cache_key]
                                cached_list.insert(0, cached_list.pop(successful_template_index))
                                print(f"⚡ 成功模板已置顶，下次将优先尝试: {os.path.basename(successful_template_path)}")
                            
                            return result_dict
                
                # 所有模板都未匹配成功
                print(f"未能定位{target_name}（已尝试 {len(image_paths)} 个模板）")
                return None
            
            # 3. 如果没有外部传入的截图，需要实时截图：按需休眠
            # 检测 OpenCV 可用性
            has_opencv = False
            try:
                import cv2
                has_opencv = True
            except ImportError:
                has_opencv = False
            
            # 获取截图（仅在需要时）
            desktop = self._get_desktop_instance()
            if desktop is None:
                print(f"RPA Desktop 实例获取失败，无法获取截图")
                return None
            current_img = desktop.take_screenshot()
            time.sleep(0.3)  # 按需休眠：只有在没有外部传入截图时才等待
            
            # 4. 按顺序遍历图片进行匹配，只要有一张匹配成功就返回
            successful_template_index = None
            successful_template_path = None
            
            for idx, img_path in enumerate(image_paths):
                print(f"🔍 尝试匹配模板: {os.path.basename(img_path)}")
                
                # 优先使用 pyautogui 进行定位
                # 处理匹配度参数
                if isinstance(confidence_threshold, list):
                    confidence_values = confidence_threshold
                elif has_opencv:
                    confidence_values = [0.8, 0.7, 0.6]  # 更通用的默认范围
                else:
                    confidence_values = [None]

                # 循环尝试不同的置信度
                for confidence in confidence_values:
                    try:
                        # 使用支持中文路径的包装函数
                        location = locate_on_screen_unicode(img_path, region=region, confidence=confidence)

                        if location:
                            l, t, w, h = location.left, location.top, location.width, location.height
                            print(f"✓ pyautogui 定位{target_name}成功 (模板: {os.path.basename(img_path)}): ({l}, {t}, {w}, {h})")
                            
                            # 记录成功的模板
                            successful_template_index = idx
                            successful_template_path = img_path
                            
                            result = {
                                "left": int(l), "top": int(t), "width": int(w), "height": int(h),
                                "x": int(l + w // 2),  # 预存中心点
                                "y": int(t + h // 2)
                            }
                            
                            # 性能优化：将成功模板移到缓存列表第一位
                            if successful_template_index is not None and successful_template_index > 0:
                                cached_list = self._template_cache[cache_key]
                                cached_list.insert(0, cached_list.pop(successful_template_index))
                                print(f"⚡ 成功模板已置顶，下次将优先尝试: {os.path.basename(successful_template_path)}")
                            
                            return result
                    except pyautogui.ImageNotFoundException:
                        continue
                    except Exception as e:
                        if "confidence" in str(e).lower() and "opencv" in str(e).lower():
                            break
                        continue

                # 如果 pyautogui 失败，使用 RPA.Images（使用已获取的截图）
                # 处理容差参数
                if isinstance(tolerance, list):
                    tolerance_values = tolerance
                else:
                    tolerance_values = [0.2, 0.3, 0.4]  # 默认递减序列，从精确到宽松

                for tol in tolerance_values:
                    try:
                        images = self._get_images_instance()
                        if images is None:
                            continue  # 继续尝试下一个模板

                        results = images.find_template_in_image(current_img, img_path, tolerance=tol)
                    except TypeError:
                        try:
                            images = self._get_images_instance()
                            if images is None:
                                continue  # 继续尝试下一个模板

                            results = images.find_template_in_image(current_img, img_path)
                        except Exception:
                            results = None

                    if results and len(results) > 0:
                        result = results[0]
                        match_left = result.left if hasattr(result, 'left') else (result[0] if isinstance(result, (list, tuple)) else 0)
                        match_top = result.top if hasattr(result, 'top') else (result[1] if isinstance(result, (list, tuple)) else 0)

                        icon_width = getattr(result, 'width', None)
                        icon_height = getattr(result, 'height', None)

                        if icon_width and icon_height:
                            l, t, w, h = match_left, match_top, icon_width, icon_height
                        else:
                            # 默认尺寸
                            l, t, w, h = match_left, match_top, 40, 40
                        
                        print(f"✓ RPA.Images 定位{target_name}成功 (模板: {os.path.basename(img_path)}): ({l}, {t}, {w}, {h})")
                        
                        # 记录成功的模板
                        successful_template_index = idx
                        successful_template_path = img_path
                        
                        result_dict = {
                            "left": int(l), "top": int(t), "width": int(w), "height": int(h),
                            "x": int(l + w // 2),  # 预存中心点
                            "y": int(t + h // 2)
                        }
                        
                        # 性能优化：将成功模板移到缓存列表第一位
                        if successful_template_index is not None and successful_template_index > 0:
                            cached_list = self._template_cache[cache_key]
                            cached_list.insert(0, cached_list.pop(successful_template_index))
                            print(f"⚡ 成功模板已置顶，下次将优先尝试: {os.path.basename(successful_template_path)}")
                        
                        return result_dict

            # 所有模板都未匹配成功
            print(f"未能定位{target_name}（已尝试 {len(image_paths)} 个模板）")
            return None
        except Exception as e:
            print(f"定位{target_name}失败: {e}")
            return None

    def find_images_all(self, image_paths: List[str], target_name: str,
                        region: tuple = None,
                        confidence: float = 0.8,
                        tolerance: float = 0.3,
                        screenshot=None) -> List[Dict[str, int]]:
        """
        【通用底层工具】在屏幕或指定区域搜索多个图片路径，返回所有找到的位置列表（去重后）。

        Args:
            image_paths: 图片路径列表（List）
            target_name: 识别目标名称，用于日志输出
            region: 搜索区域 (left, top, width, height)
            confidence: PyAutoGUI 置信度 (0.0-1.0)
            tolerance: RPA.Images 容差 (0.1严格, 0.5宽松)
            screenshot: 外部传入的截图对象

        Returns:
            List[Dict]: 包含位置信息的字典列表，找不到返回空列表 []
        """
        all_matches = []
        seen_positions = set() # 用于坐标去重

        # 1. 统一置信度尝试序列 (针对 PyAutoGUI + OpenCV)
        # 如果有 OpenCV，尝试当前及稍低一档的置信度以提高鲁棒性
        conf_values = [confidence, confidence - 0.1] if confidence > 0.4 else [confidence]

        # --- 第一阶段：PyAutoGUI 引擎 ---
        for path in image_paths:
            if not os.path.exists(path):
                continue

            for cv in conf_values:
                try:
                    # locateAllOnScreen 返回所有匹配位置
                    matches = list(pyautogui.locateAllOnScreen(path, region=region, confidence=cv))
                    if matches:
                        for m in matches:
                            # 简单的像素级去重 (5像素半径内视为同一个图标)
                            pos_key = (int(m.left) // 5, int(m.top) // 5)
                            if pos_key not in seen_positions:
                                all_matches.append({
                                    "left": int(m.left), "top": int(m.top),
                                    "width": int(m.width), "height": int(m.height),
                                    "x": int(m.left + m.width // 2),
                                    "y": int(m.top + m.height // 2)
                                })
                                seen_positions.add(pos_key)
                        break # 当前图片找到匹配，不再尝试更低置信度
                except Exception:
                    continue

        # --- 第二阶段：RPA.Images 引擎 (保底) ---
        if not all_matches:
            images_inst = self._get_images_instance()
            desktop_inst = self._get_desktop_instance()

            if images_inst and desktop_inst:
                # 若无外部截图则现场获取
                if screenshot is None:
                    screenshot = desktop_inst.take_screenshot()

                for path in image_paths:
                    if not os.path.exists(path): continue
                    try:
                        # 使用传入的 tolerance 参数
                        results = images_inst.find_template_in_image(screenshot, path, tolerance=tolerance)
                        if results:
                            for res in results:
                                l = int(res.left if hasattr(res, 'left') else res[0])
                                t = int(res.top if hasattr(res, 'top') else res[1])
                                w = int(getattr(res, 'width', 20))
                                h = int(getattr(res, 'height', 20))

                                # 手动过滤区域 (RPA在Image对象搜图时没有region参数)
                                if region:
                                    r_l, r_t, r_w, r_h = region
                                    if not (r_l <= l <= r_l + r_w and r_t <= t <= r_t + r_h):
                                        continue
                                pos_key = (l // 5, t // 5)
                                if pos_key not in seen_positions:
                                    all_matches.append({
                                        "left": l, "top": t, "width": w, "height": h,
                                        "x": l + w // 2, "y": t + h // 2
                                    })
                                    seen_positions.add(pos_key)
                    except Exception:
                        continue

        if all_matches:
            print(f"✓ {target_name} 识别成功: 找到 {len(all_matches)} 个目标")
        else:
            print(f"× {target_name} 识别失败: 未找到匹配项")

        return all_matches

    def get_color_label(self, screenshot: Any,
                       x: int,
                       y: int,
                       color_map: Dict[str, Tuple[int, int, int]],
                       threshold: float = 30.0) -> str:
        """
        【通用工具】检测坐标点的颜色，并匹配预定义的颜色标签。

        Args:
            screenshot: PIL Image对象 或 图片路径字符串
            x, y: 检测坐标 (像素)
            color_map: 颜色标签映射，如 {'current': (221,221,221), 'normal': (255,255,255)}
            threshold: 颜色距离阈值 (Float)，超过此值返回 'unknown'

        Returns:
            匹配的颜色标签字符串，或 'unknown'
        """
        try:
            from PIL import Image

            # 1. 智能加载图片 (支持路径字符串或PIL对象)
            img = screenshot if hasattr(screenshot, 'getpixel') else Image.open(screenshot)

            # 2. 坐标校验 (防止索引越界)
            width, height = img.size
            if not (0 <= x < width and 0 <= y < height):
                return 'unknown'

            # 3. 获取像素颜色并处理通道
            pixel = img.getpixel((int(x), int(y)))
            if isinstance(pixel, int):  # 兼容灰度图
                pixel_rgb = (pixel, pixel, pixel)
            else:
                pixel_rgb = pixel[:3]   # 兼容RGBA，只取前三位RGB

            # 4. 颜色距离算法
            def color_distance(c1, c2):
                return sum((a - b) ** 2 for a, b in zip(c1, c2)) ** 0.5

            # 5. 计算距离映射
            distances = {label: color_distance(pixel_rgb, target) for label, target in color_map.items()}

            # 6. 匹配最接近的颜色
            closest_label = min(distances, key=distances.get)
            min_distance = distances[closest_label]

            # 7. 最终判定
            return str(closest_label) if min_distance <= threshold else 'unknown'

        except Exception:
            # 发生任何错误（如图片损坏、库缺失等）均返回 unknown，保证主程序不崩溃
            return 'unknown'

    def perform_ocr(self, image_input: Any,
                    region: Optional[Tuple[int, int, int, int]] = None,
                    scale_factor: float = 1.0,
                    use_blur: bool = False) -> Optional[str]:
        """
        【通用OCR方法】对图片进行OCR识别

        Args:
            image_input: PIL Image对象、numpy数组、图片路径、bytes或截图对象
            region: 识别区域 (left, top, width, height)，None表示全图识别
            scale_factor: 图片放大倍数，默认1.0（提高准确率）
            use_blur: 是否使用高斯模糊预处理，默认False

        Returns:
            识别出的文本，失败返回None
        """
        try:
            from PIL import Image
            import io
            import numpy as np
            import requests

            # 1. 统一图片输入处理
            if image_input is None:
                # 实时截图
                desktop = self._get_desktop_instance()
                if desktop is None:
                    print("警告: 无法获取桌面实例进行截图")
                    return None
                image_input = desktop.take_screenshot()

            # 处理不同类型的输入
            if isinstance(image_input, str):
                # 文件路径
                img = Image.open(image_input)
            elif hasattr(image_input, 'size'):
                # PIL Image对象
                img = image_input
            elif hasattr(image_input, 'shape'):
                # numpy数组
                img = Image.fromarray(image_input)
            else:
                # bytes或其他
                img = Image.open(io.BytesIO(image_input))

            # 2. 区域裁剪（如果指定了区域）
            if region:
                left, top, width, height = region
                right = left + width
                bottom = top + height
                # 确保坐标在图片范围内
                img_width, img_height = img.size
                left = max(0, min(left, img_width))
                top = max(0, min(top, img_height))
                right = max(left, min(right, img_width))
                bottom = max(top, min(bottom, img_height))

                if right > left and bottom > top:
                    img = img.crop((left, top, right, bottom))

            # 3. 图片预处理
            # 转换为灰度图
            if img.mode != 'L':
                img = img.convert('L')

            # 放大图片（提高识别准确率）
            if scale_factor != 1.0:
                new_width = int(img.width * scale_factor)
                new_height = int(img.height * scale_factor)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

            # 高斯模糊预处理（减少噪声）
            if use_blur:
                try:
                    import cv2
                    img_array = np.array(img)
                    img_array = cv2.GaussianBlur(img_array, (3, 3), 0)
                    img = Image.fromarray(img_array, mode='L')
                except ImportError:
                    # OpenCV不可用，跳过模糊处理
                    pass

            # 4. 转换为二进制流（用于 files 参数，使用 JPEG 压缩减少传输体积）
            buffer = io.BytesIO()
            # 确保是 RGB 模式（JPEG 需要）
            if img.mode == 'L':
                img_rgb = img.convert('RGB')
            else:
                img_rgb = img
            # 使用 JPEG 格式，quality=80 可大幅减少文件体积（约减少 60-80%）
            img_rgb.save(buffer, format='JPEG', quality=80, optimize=True)
            buffer.seek(0)  # 重置指针到开头

            # 5. 调用远程 OCR API（使用 files 参数）
            response = requests.post(
                self.ocr_api_url,
                files={'file': ('image.jpg', buffer, 'image/jpeg')},
                timeout=self.ocr_api_timeout
            )
            
            if response.status_code != 200:
                print(f"✗ OCR API 请求失败: HTTP {response.status_code}")
                return None
            
            # 6. 解析响应
            result = response.json()
            print(f"DEBUG: OCR Raw Data: {result}")
            
            if result.get('code') != 200:
                print(f"✗ OCR API 返回错误: {result.get('message', 'Unknown error')}")
                return None
            
            data = result.get('data', [])
            if not data:
                return None
            
            # 7. 拼接所有识别结果的文本
            print(f"✓ OCR识别到 {len(data)} 行文字:")
            for idx, item in enumerate(data, 1):
                text_line = item.get('raw_text', '')
                print(f"  [{idx}] {text_line}")
            
            full_text = "".join([item.get('raw_text', '') for item in data])
            return full_text.strip() if full_text else None

        except Exception as e:
            print(f"OCR识别失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def find_text_position(self, target_text: str, region: Optional[Tuple[int, int, int, int]] = None,
                          image_input: Any = None, scale_factor: float = 1.0,
                          use_blur: bool = False) -> Optional[Dict[str, Any]]:
        """
        查找指定文字的位置信息（带坐标）
        
        核心逻辑：复用 perform_ocr 的图片预处理逻辑，但返回文字的详细坐标信息
        
        Args:
            target_text: 目标文字（支持模糊匹配，使用 in 判断）
            region: 识别区域 (left, top, width, height)，None表示全图识别
            image_input: PIL Image对象、numpy数组、图片路径、bytes或截图对象
            scale_factor: 图片放大倍数，默认1.0（提高准确率）
            use_blur: 是否使用高斯模糊预处理，默认False
        
        Returns:
            包含位置信息的字典：
            - left, top, right, bottom: 文字框的边界坐标（全屏绝对坐标）
            - center: 中心点坐标 {'x': int, 'y': int}（全屏绝对坐标）
            - raw_text: 识别到的原始文字
            未找到则返回 None
        
        注意：
            - 所有坐标都是相对于屏幕的全屏绝对坐标
            - 自动处理 scale_factor 和 region 的坐标转换
        """
        try:
            from PIL import Image
            import io
            import numpy as np
            import requests
            
            # 1. 统一图片输入处理
            if image_input is None:
                # 实时截图
                desktop = self._get_desktop_instance()
                if desktop is None:
                    print("警告: 无法获取桌面实例进行截图")
                    return None
                image_input = desktop.take_screenshot()
            
            # 2. 处理不同类型的输入（复用 perform_ocr 的逻辑）
            if isinstance(image_input, str):
                # 文件路径
                img = Image.open(image_input)
            elif hasattr(image_input, 'size'):
                # PIL Image对象
                img = image_input
            elif hasattr(image_input, 'shape'):
                # numpy数组
                img = Image.fromarray(image_input)
            else:
                # bytes或其他
                img = Image.open(io.BytesIO(image_input))
            
            # 3. 区域裁剪（如果指定了区域）- 保存 region_left/top 用于坐标转换
            region_left = 0
            region_top = 0
            if region:
                left, top, width, height = region
                right = left + width
                bottom = top + height
                # 确保坐标在图片范围内
                img_width, img_height = img.size
                left = max(0, min(left, img_width))
                top = max(0, min(top, img_height))
                right = max(left, min(right, img_width))
                bottom = max(top, min(bottom, img_height))
                
                if right > left and bottom > top:
                    # ✅ 保存 region 的起始坐标，用于后续坐标转换
                    region_left = left
                    region_top = top
                    img = img.crop((left, top, right, bottom))
                else:
                    print(f"✗ [文字定位] 无效的区域: {region}")
                    return None
            
            # 4. 图片预处理（复用 perform_ocr 的逻辑）
            # 转换为灰度图
            if img.mode != 'L':
                img = img.convert('L')
            
            # 放大图片（提高识别准确率）
            if scale_factor != 1.0:
                new_width = int(img.width * scale_factor)
                new_height = int(img.height * scale_factor)
                img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
            
            # 高斯模糊预处理（减少噪声）
            if use_blur:
                try:
                    import cv2
                    img_array = np.array(img)
                    img_array = cv2.GaussianBlur(img_array, (3, 3), 0)
                    img = Image.fromarray(img_array, mode='L')
                except ImportError:
                    # OpenCV不可用，跳过模糊处理
                    pass
            
            # 5. 转换为二进制流（用于 files 参数，使用 JPEG 压缩减少传输体积）
            buffer = io.BytesIO()
            # 确保是 RGB 模式（JPEG 需要）
            if img.mode == 'L':
                img_rgb = img.convert('RGB')
            else:
                img_rgb = img
            # 使用 JPEG 格式，quality=80 可大幅减少文件体积（约减少 60-80%）
            img_rgb.save(buffer, format='JPEG', quality=80, optimize=True)
            buffer.seek(0)  # 重置指针到开头
            
            # 6. 调用远程 OCR API（使用 files 参数）
            response = requests.post(
                self.ocr_api_url,
                files={'file': ('image.jpg', buffer, 'image/jpeg')},
                timeout=self.ocr_api_timeout
            )
            
            if response.status_code != 200:
                print(f"✗ OCR API 请求失败: HTTP {response.status_code}")
                return None
            
            # 7. 解析响应
            result = response.json()
            print(f"DEBUG: OCR Raw Data: {result}")
            
            if result.get('code') != 200:
                print(f"✗ OCR API 返回错误: {result.get('message', 'Unknown error')}")
                return None
            
            data = result.get('data', [])
            if not data:
                print(f"✗ [文字定位] OCR未识别到任何文字")
                return None
            
            print(f"✓ [文字定位] OCR识别到 {len(data)} 行文字:")
            for idx, item in enumerate(data, 1):
                text_line = item.get('raw_text', '')
                print(f"  [{idx}] {text_line}")
            
            # 8. 遍历结果，查找包含目标文字的项目
            for item in data:
                recognized_text = item.get('raw_text', '')
                
                # 模糊匹配：检查是否包含目标文字
                if target_text in recognized_text:
                    # 9. 获取 API 返回的坐标（相对于发送的图片，即放大后的图片）
                    api_left = item.get('left', 0)
                    api_top = item.get('top', 0)
                    api_right = item.get('right', 0)
                    api_bottom = item.get('bottom', 0)
                    
                    # 10. ✅ 坐标校正：从放大后的图片坐标 -> 原始裁剪图片坐标
                    # 先除以 scale_factor 得到相对于原始裁剪图片的坐标
                    if scale_factor != 1.0:
                        relative_left = api_left / scale_factor
                        relative_top = api_top / scale_factor
                        relative_right = api_right / scale_factor
                        relative_bottom = api_bottom / scale_factor
                    else:
                        relative_left = api_left
                        relative_top = api_top
                        relative_right = api_right
                        relative_bottom = api_bottom
                    
                    # 11. ✅ 坐标校正：如果指定了 region，加上 region 的起始坐标，转换成全屏绝对坐标
                    absolute_left = int(region_left + relative_left)
                    absolute_top = int(region_top + relative_top)
                    absolute_right = int(region_left + relative_right)
                    absolute_bottom = int(region_top + relative_bottom)
                    
                    # 12. 计算中心点
                    center_x = int((absolute_left + absolute_right) / 2)
                    center_y = int((absolute_top + absolute_bottom) / 2)
                    
                    # 13. 构建返回字典
                    geometry = {
                        'left': absolute_left,
                        'top': absolute_top,
                        'right': absolute_right,
                        'bottom': absolute_bottom,
                        'center': {'x': center_x, 'y': center_y},
                        'raw_text': recognized_text
                    }
                    
                    print(f"✓ [文字定位] 找到文字 '{target_text}'，位置: ({center_x}, {center_y})")
                    return geometry
            
            print(f"✗ [文字定位] 未找到包含 '{target_text}' 的文字")
            return None
            
        except Exception as e:
            print(f"✗ [文字定位] 定位失败: {e}")
            import traceback
            traceback.print_exc()
            return None

    def clear_all_screenshots(self):
        """
        清除当前工作目录下所有文件名包含 'screenshot' 且后缀为 '.png' 的文件
        
        用于清理测试或运行过程中产生的截图文件，释放磁盘空间
        
        Returns:
            int: 成功删除的文件数量
        """
        try:
            # 获取当前工作目录
            current_dir = os.getcwd()
            
            # 构建搜索模式：查找所有包含 'screenshot' 且后缀为 '.png' 的文件
            # 支持大小写不敏感匹配
            pattern = os.path.join(current_dir, "*screenshot*.png")
            
            # 查找所有匹配的文件
            screenshot_files = glob.glob(pattern, recursive=False)
            # 同时查找大写变体
            screenshot_files.extend(glob.glob(os.path.join(current_dir, "*Screenshot*.png"), recursive=False))
            screenshot_files.extend(glob.glob(os.path.join(current_dir, "*SCREENSHOT*.png"), recursive=False))
            
            # 去重（避免重复删除）
            screenshot_files = list(set(screenshot_files))
            
            if not screenshot_files:
                print("📁 未找到需要清理的截图文件")
                return 0
            
            deleted_count = 0
            failed_count = 0
            
            print(f"🗑️  开始清理截图文件，共找到 {len(screenshot_files)} 个文件...")
            
            for file_path in screenshot_files:
                try:
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                        deleted_count += 1
                        print(f"  ✓ 已删除: {os.path.basename(file_path)}")
                except PermissionError:
                    print(f"  ⚠️  文件被占用，跳过: {os.path.basename(file_path)}")
                    failed_count += 1
                except FileNotFoundError:
                    # 文件已被删除，忽略
                    pass
                except Exception as e:
                    print(f"  ✗ 删除失败: {os.path.basename(file_path)}, 错误: {e}")
                    failed_count += 1
            
            print(f"✅ 清理完成: 成功删除 {deleted_count} 个文件" + (f"，失败 {failed_count} 个" if failed_count > 0 else ""))
            return deleted_count
            
        except Exception as e:
            print(f"❌ 清理截图文件时发生错误: {e}")
            return 0


class UIAutomationManager:
    """UI Automation 管理器：基于 uiautomation 库进行UI自动化操作"""

    def __init__(self):
        self.current_window = None
        self.current_app_name = None

    def bind_window(self, app_name: str):
        """
        绑定指定的应用窗口

        Args:
            app_name: 应用名称 (如 'WeChat', 'Chrome')

        Returns:
            找到的窗口对象或None
        """
        timeout = 10  # 固定超时时间

        # 缓存检查：只有当应用名匹配且已缓存的窗口仍然有效时，才返回缓存
        if self.current_app_name == app_name and self.current_window and self.current_window.Exists(0):
            print(f"✓ 使用缓存的 {app_name} 窗口: {getattr(self.current_window, 'Name', 'Unknown')}")
            self.current_window.SetActive()  # 确保窗口切换到前台
            return self.current_window

        try:
            print(f"正在查找 {app_name} 窗口...")

            if app_name not in APP_CONFIGS:
                print(f"✗ 未找到应用 '{app_name}' 的配置")
                return None

            config = APP_CONFIGS[app_name]

            # 方式1: 通过标题关键词查找
            for title_keyword in config['title_keywords']:
                window = auto.WindowControl(searchDepth=1, Name=title_keyword)
                if window.Exists(timeout):
                    print(f"✓ 通过标题 '{title_keyword}' 成功找到 {app_name} 窗口")
                    self.current_window = window  # 缓存窗口对象
                    self.current_app_name = app_name  # 记录应用名
                    return window

            # 方式2: 通过类名查找
            for class_name in config['main_classes']:
                window = auto.WindowControl(searchDepth=1, ClassName=class_name)
                if window.Exists(timeout):
                    print(f"✓ 通过类名 '{class_name}' 成功找到 {app_name} 窗口")
                    self.current_window = window  # 缓存窗口对象
                    self.current_app_name = app_name  # 记录应用名
                    return window

            # 方式3: 通过进程名查找
            for process_name in config['process_names']:
                import psutil
                pids = []
                for proc in psutil.process_iter(['pid', 'name']):
                    try:
                        if process_name.lower() in proc.info['name'].lower():
                            pids.append(proc.info['pid'])
                    except:
                        continue

                if pids:
                    # 查找所有窗口，匹配进程ID
                    all_windows = auto.GetRootControl().GetChildren()
                    candidate_windows = []

                    for window in all_windows:
                        if hasattr(window, 'ProcessId') and window.ProcessId in pids:
                            candidate_windows.append(window)

                    if candidate_windows:
                        # 选择第一个可见的窗口
                        for window in candidate_windows:
                            if window.IsVisible():
                                print(f"✓ 通过进程 '{process_name}' 成功找到 {app_name} 窗口: {window.Name}")
                                self.current_window = window  # 缓存窗口对象
                                self.current_app_name = app_name  # 记录应用名
                                return window

            print(f"✗ 未找到 {app_name} 窗口")
            return None

        except Exception as e:
            print(f"查找 {app_name} 窗口失败: {e}")
            return None

    def clear_cache(self):
        """
        清除缓存的窗口对象和应用名，强制下次调用时重新查找窗口
        """
        self.current_window = None
        self.current_app_name = None
        print("✓ 已清除窗口缓存")

    def click_element(self, name: str, control_type: str = "ButtonControl", timeout: int = 5):
        """
        通用点击方法：屏蔽 uiautomation 细节
        """
        if not self.current_window:
            print("✗ 错误：尚未绑定任何窗口")
            return False

        # 动态获取 uiautomation 的控件类
        # 例如：ButtonControl, EditControl, TextControl 等
        ControlClass = getattr(auto, control_type, auto.ButtonControl)
        element = ControlClass(searchParent=self.current_window, Name=name)

        if element.Exists(timeout):
            element.Click()
            return True
        else:
            print(f"✗ 错误：未找到控件 '{name}'")
            return False

    def find_list_control(self, name: str, timeout: int = 5):
        """
        专门查找列表控件并返回，给 scroll_and_collect 使用
        """
        list_ctrl = auto.ListControl(searchParent=self.current_window, Name=name)
        if list_ctrl.Exists(timeout):
            return list_ctrl
        return None

    def _extract_visible_data(self, control, attr_name="Name"):
        """
        【抓取层】Parser: 仅提取当前 UI 树中可见的元素属性
        """
        data = []
        # GetChildren() 类似于"截图"当前的 UI 树子节点
        for item in control.GetChildren():
            try:
                # 动态获取属性值（如 Name, AutomationId 等）
                val = getattr(item, attr_name)
                if val:
                    data.append(val)
            except (AttributeError, Exception):
                continue
        return data

    def _perform_scroll(self, control, steps=1):
        """
        【动作层】Action: 模拟物理滚动，强制等待 UI 刷新
        """
        control.WheelDown(wheelTimes=steps)
        # 核心：必须留出时间给微信内存加载新数据
        time.sleep(0.5)

    def scroll_and_collect(self, list_control, attr_name="Name", filter_list=None):
        """
        【调度层】Coordinator: 核心算法，负责协调抓取、去重、滚动和停止判定
        """
        if not list_control.Exists(0):
            print("Warning: 目标列表控件不存在")
            return []

        final_results = set()  # 使用 set 自动去重
        filter_set = set(filter_list) if filter_list else set()

        no_new_data_limit = 3  # 判定到底的阈值
        no_new_data_count = 0

        while no_new_data_count < no_new_data_limit:
            # 1. 抓取
            current_batch = self._extract_visible_data(list_control, attr_name)

            size_before = len(final_results)

            # 2. 存入结果集
            for item in current_batch:
                if item not in filter_set:
                    final_results.add(item)

            # 3. 增量判定
            if len(final_results) == size_before:
                no_new_data_count += 1
                print(f"未发现新条目，重试计数: {no_new_data_count}/{no_new_data_limit}")
            else:
                no_new_data_count = 0  # 只要有新的，就重置计数器
                print(f"已收集: {len(final_results)} 条记录")

            # 4. 执行滚动
            self._perform_scroll(list_control)

        return list(final_results)


# =============================================================================
# 全局实例创建：提供简洁的访问接口
# =============================================================================

def imread_unicode(image_path: str, flags: int = -1):
    """
    支持中文路径的图片读取函数（使用 np.fromfile 和 cv2.imdecode）
    
    Args:
        image_path: 图片路径（支持中文路径）
        flags: OpenCV 读取标志，默认 -1（读取原始图像，包括 alpha 通道）
    
    Returns:
        numpy.ndarray: 图片数组，失败返回 None
    
    Note:
        此函数解决了 cv2.imread 不支持中文路径的问题
    """
    try:
        import cv2
        # 使用 np.fromfile 读取文件（支持中文路径）
        img_array = np.fromfile(image_path, dtype=np.uint8)
        # 使用 cv2.imdecode 解码图片
        img = cv2.imdecode(img_array, flags)
        return img
    except ImportError:
        print("⚠️ OpenCV 未安装，无法使用 imread_unicode")
        return None
    except Exception as e:
        print(f"❌ 读取图片失败: {image_path}, 错误: {e}")
        return None


def locate_on_screen_unicode(image_path: str, region: Optional[Tuple[int, int, int, int]] = None, confidence: Optional[float] = None):
    """
    支持中文路径的 pyautogui.locateOnScreen 包装函数
    
    Args:
        image_path: 图片路径（支持中文路径）
        region: 搜索区域 (left, top, width, height)，可选
        confidence: 匹配置信度，可选
    
    Returns:
        pyautogui 定位结果，失败返回 None
    
    Note:
        此函数解决了 pyautogui.locateOnScreen 不支持中文路径的问题
        通过临时复制文件到英文路径来解决
        同时检查图片路径和工作目录是否包含中文
    """
    try:
        import tempfile
        import shutil
        
        # 转换为绝对路径
        abs_image_path = os.path.abspath(image_path)
        
        # 检查路径是否包含非ASCII字符（包括中文）
        # 同时检查当前工作目录是否包含中文
        has_unicode_in_path = False
        try:
            abs_image_path.encode('ascii')
            # 检查当前工作目录
            cwd = os.getcwd()
            try:
                cwd.encode('ascii')
            except UnicodeEncodeError:
                has_unicode_in_path = True
        except UnicodeEncodeError:
            has_unicode_in_path = True
        
        # 如果路径或工作目录包含中文，使用临时文件
        if has_unicode_in_path:
            # 创建临时文件（使用英文路径）
            temp_dir = tempfile.gettempdir()
            file_ext = os.path.splitext(abs_image_path)[1] or '.png'
            temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=file_ext, dir=temp_dir)
            temp_path = temp_file.name
            temp_file.close()
            
            try:
                # 复制文件到临时路径
                shutil.copy2(abs_image_path, temp_path)
                
                # 使用临时路径调用 pyautogui
                if confidence is not None:
                    if region:
                        result = pyautogui.locateOnScreen(temp_path, region=region, confidence=confidence)
                    else:
                        result = pyautogui.locateOnScreen(temp_path, confidence=confidence)
                else:
                    if region:
                        result = pyautogui.locateOnScreen(temp_path, region=region)
                    else:
                        result = pyautogui.locateOnScreen(temp_path)
                
                return result
            finally:
                # 清理临时文件
                try:
                    if os.path.exists(temp_path):
                        os.remove(temp_path)
                except Exception:
                    pass
        else:
            # 路径和工作目录都是纯ASCII，直接使用
            if confidence is not None:
                if region:
                    return pyautogui.locateOnScreen(abs_image_path, region=region, confidence=confidence)
                else:
                    return pyautogui.locateOnScreen(abs_image_path, confidence=confidence)
            else:
                if region:
                    return pyautogui.locateOnScreen(abs_image_path, region=region)
                else:
                    return pyautogui.locateOnScreen(abs_image_path)
    except Exception as e:
        print(f"❌ locate_on_screen_unicode 失败: {image_path}, 错误: {e}")
        return None


# 创建管理器实例
window_manager = WindowManager()
input_manager = InputManager()
image_manager = ImageManager()
ui_automation_manager = UIAutomationManager()

