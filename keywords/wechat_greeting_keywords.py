"""微信问候语关键字库 - 基于wechat_greeting_common公共方法"""
import os
import sys
import time
import random
import requests
import queue
import threading
import hashlib
from typing import Optional, Dict, Any, List
from robot.api.deco import keyword
from pathlib import Path

# 确保 script 目录在 Python 路径中，以便导入 commons 模块
_script_dir = Path(__file__).parent.parent  # keywords 的父目录就是 script
if str(_script_dir) not in sys.path:
    sys.path.insert(0, str(_script_dir))

# 导入通用工具管理器
from commons.wechat_greeting_common import (
    window_manager,
    input_manager,
    image_manager,
    ui_automation_manager,
    IS_MAC,
    IS_WIN
)

# UI元素匹配参数配置
ICON_CONFIG = {
    "contact_gray_icon": {  # 灰色通讯录图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "contact_green_icon": {  # 绿色通讯录图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "contact_list_expanded": {  # 联系人列表展开状态图标（竖向▼）
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "contact_list_collapsed": {  # 联系人列表折叠状态图标（横向▶）
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "friend_settings_icon": {  # 好友设置图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "friend_wxid_icon": {  # 微信ID图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "friend_area_icon": {  # 地区图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "searching_icon": {  # 搜索图标
        "conf": [0.9, 0.8, 0.7],
        "tol": [0.1, 0.2, 0.3]
    },
    "default": {  # 默认配置
        "conf": [0.8, 0.7, 0.6],
        "tol": [0.2, 0.3, 0.4]
    }
}

def _get_icon_config(icon_name: str) -> Dict[str, Any]:
    """获取UI元素的匹配参数配置

    Args:
        icon_name: 图片名称（不含扩展名），如 "contact_gray_icon"

    Returns:
        包含conf和tol的配置字典
    """
    return ICON_CONFIG.get(icon_name, ICON_CONFIG["default"])

# API配置
API_BASE_URL: Optional[str] = None

def set_api_base_url(url: str) -> None:
    """设置 API 基础 URL

    Args:
        url: API基础URL，如 "http://127.0.0.1:3001"
    """
    global API_BASE_URL
    API_BASE_URL = url
    print(f"✓ API基础URL已设置为: {API_BASE_URL}")

@keyword("设置 API 基础 URL")
def set_api_base_url_keyword(url: str) -> None:
    """设置 API 基础 URL（Robot Framework 关键字）

    Args:
        url: API基础URL，如 "http://127.0.0.1:3001"
    """
    set_api_base_url(url)

@keyword("查找微信窗口")
def find_wechat_window(max_retries: int = 3) -> bool:
        """查找并激活微信窗口（带重试机制）"""
        for attempt in range(max_retries):
            print(f"查找微信窗口 (尝试 {attempt + 1}/{max_retries})...")

            try:
                if window_manager.activate_application("WeChat"):
                    return True

            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"查找微信窗口失败 (尝试 {attempt + 1}/{max_retries}): {e}, 重试中...")
                    time.sleep(1)
                else:
                    print(f"查找微信窗口失败 (已达最大重试次数): {e}")
                    return False

        return False


@keyword("打开通讯录")
def open_contacts(max_retries: int = 3) -> bool:
        """打开微信通讯录"""

        # 准备阶段：定义图标路径和配置
        script_dir = os.path.dirname(os.path.abspath(__file__))
        gray_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_gray_icon"))
        green_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_green_icon"))

        # 获取通讯录图标的匹配参数配置
        gray_config = _get_icon_config("contact_gray_icon")
        green_config = _get_icon_config("contact_green_icon")

        # 获取微信窗口区域作为搜索区域
        candidates = window_manager.find_windows_by_features(
            process_names=['wechat', '微信', 'weixin'],
            main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
            title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
            blacklisted_classes=['Chrome_WidgetWin'],
            min_size=(0, 0)
        )

        if not candidates:
            return False

        hwnd = candidates[0][0]
        window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
        search_region = (
            window_region['left'], window_region['top'],
            window_region['width'], window_region['height']
        ) if window_region else None

        # 定义要尝试的图标配置
        icons_config = [
            (gray_icon_path, "灰色通讯录图标", gray_config),
            (green_icon_path, "绿色通讯录图标", green_config)
        ]

        # 尝试点击图标
        for attempt in range(max_retries):
            print(f"尝试打开通讯录 (第 {attempt + 1}/{max_retries} 次)...")

            for icon_path, icon_name, config in icons_config:
                try:
                    # 查找并点击图标（通用方法已包含详细调试输出）
                    location = image_manager.find_image(
                        image_path=icon_path,
                        target_name=icon_name,
                        region=search_region,
                        confidence_threshold=config["conf"],
                        tolerance=config["tol"]
                    )

                    if location and input_manager.click_at(
                        x=location["x"], y=location["y"],
                        target_name=icon_name
                    ):
                        return True

                except Exception:
                    continue

            # 所有图标尝试失败，等待后重试
            if attempt < max_retries - 1:
                time.sleep(1)

        return False

@keyword("检查并打开联系人列表")
def check_and_open_contacts_list(max_retries: int = 3) -> Optional[Dict[str, int]]:
    """检查并打开联系人列表（刷新列表状态）

    逻辑：
    1. 如果识别到竖向图标▼（已展开）→ 点击折叠 → 识别横向图标▶ → 再点击展开（刷新列表）
    2. 如果只识别到横向图标▶（已折叠）→ 直接点击展开
    3. 如果两种都识别不到 → 返回 None

    Args:
        max_retries: 最大重试次数（预留参数，暂未使用）

    Returns:
        Optional[Dict[str, int]]: 最后点击的图标坐标 {'x': int, 'y': int}，未找到返回None
    """

    # 准备阶段：定义图标路径
    script_dir = os.path.dirname(os.path.abspath(__file__))
    expanded_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_list_expanded"))
    collapsed_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_list_collapsed"))

    # 获取配置
    expanded_config = _get_icon_config("contact_list_expanded")
    collapsed_config = _get_icon_config("contact_list_collapsed")

    # 获取微信窗口区域作为搜索区域
    candidates = window_manager.find_windows_by_features(
        process_names=['wechat', '微信', 'weixin'],
        main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
        title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
        blacklisted_classes=['Chrome_WidgetWin'],
        min_size=(0, 0)
    )

    if not candidates:
        print("✗ 未找到微信窗口")
        return None

    hwnd = candidates[0][0]
    window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
    search_region = (
        window_region['left'], window_region['top'],
        window_region['width'], window_region['height']
    ) if window_region else None

    # 状态检测：识别当前列表状态
    print("🔍 检查联系人列表状态...")
    
    # 优先检测展开状态（竖向图标▼）
    print("  - 识别竖向图标▼（展开状态）...")
    expanded_location = image_manager.find_image(
        image_path=expanded_icon_path,
        target_name="联系人列表竖向状态图标",
        region=search_region,
        confidence_threshold=expanded_config["conf"],
        tolerance=expanded_config["tol"]
    )

    if expanded_location:
        print(f"  ✓ 识别到竖向图标▼，位置: ({expanded_location['x']}, {expanded_location['y']})")
        print("  → 步骤1：点击竖向图标▼，折叠列表...")
        
        if not input_manager.click_at(
            x=expanded_location["x"],
            y=expanded_location["y"],
            target_name="联系人列表竖向状态图标"
        ):
            print("  ✗ 点击竖向图标失败")
            return None
        
        print("  ✓ 成功点击竖向图标")
        time.sleep(0.5)  # 等待折叠动画完成
        
        # 验证：识别横向图标▶
        print("  → 步骤2：验证折叠结果，识别横向图标▶...")
        collapsed_location = image_manager.find_image(
            image_path=collapsed_icon_path,
            target_name="联系人列表横向状态图标",
            region=search_region,
            confidence_threshold=collapsed_config["conf"],
            tolerance=collapsed_config["tol"]
        )
        
        if not collapsed_location:
            print("  ✗ 未识别到横向图标，折叠可能未生效")
            return {"x": expanded_location["x"], "y": expanded_location["y"]}
        
        print(f"  ✓ 识别到横向图标▶，位置: ({collapsed_location['x']}, {collapsed_location['y']})")
        print("  → 步骤3：点击横向图标▶，重新展开列表...")
        
        if input_manager.click_at(
            x=collapsed_location["x"],
            y=collapsed_location["y"],
            target_name="联系人列表横向状态图标"
        ):
            print("  ✓ 成功点击横向图标，列表已重新展开（刷新完成）")
            return {"x": collapsed_location["x"], "y": collapsed_location["y"]}
        else:
            print("  ✗ 点击横向图标失败")
            return {"x": expanded_location["x"], "y": expanded_location["y"]}

    # 检测折叠状态（横向图标▶）
    print("  - 识别横向图标▶（折叠状态）...")
    collapsed_location = image_manager.find_image(
        image_path=collapsed_icon_path,
        target_name="联系人列表横向状态图标",
        region=search_region,
        confidence_threshold=collapsed_config["conf"],
        tolerance=collapsed_config["tol"]
    )

    if collapsed_location:
        print(f"  ✓ 识别到横向图标▶，位置: ({collapsed_location['x']}, {collapsed_location['y']})")
        print("  → 点击横向图标▶，展开列表...")
        
        if input_manager.click_at(
            x=collapsed_location["x"],
            y=collapsed_location["y"],
            target_name="联系人列表横向状态图标"
        ):
            print("  ✓ 成功点击横向图标，列表已展开")
            time.sleep(0.3)  # 等待展开动画完成
            return {"x": collapsed_location["x"], "y": collapsed_location["y"]}
        else:
            print("  ✗ 点击横向图标失败")
            return None

    # 两种图标都未识别到
    print("  ✗ 未识别到联系人列表图标（竖向▼或横向▶）")
    print("  💡 提示：请检查图标配置或微信界面状态")
    return None


@keyword("点击第一个联系人")
def click_first_contact(contact_list_position: Dict[str, int]) -> bool:
    """点击第一个联系人

    根据联系人列表图标的位置，计算第一个联系人的位置并点击

    Args:
        contact_list_position: 联系人列表图标的位置坐标 {'x': int, 'y': int}

    Returns:
        bool: 点击是否成功
    """
    if not contact_list_position or 'x' not in contact_list_position or 'y' not in contact_list_position:
        print("✗ 无效的联系人列表位置参数")
        return False

    # 计算第一个联系人的位置：图标y坐标向下80px
    icon_x = contact_list_position['x']
    icon_y = contact_list_position['y']
    first_contact_x = icon_x
    first_contact_y = icon_y + 80

    print(f"计算第一个联系人位置: 图标位置({icon_x}, {icon_y}) -> 联系人位置({first_contact_x}, {first_contact_y})")

    # 点击第一个联系人的位置
    success = input_manager.click_at(
        x=first_contact_x,
        y=first_contact_y,
        target_name="第一个联系人"
    )

    if success:
        print("✓ 成功点击第一个联系人")
        return True
    else:
        print("✗ 点击第一个联系人失败")
        return False


# 模块级别的正则表达式编译（优化：避免每次调用都编译）
import re
_WXID_PATTERN = re.compile(r"微信号[:：]\s*([a-zA-Z0-9_\-]+)")
_AREA_PATTERN = re.compile(r"地区[:：]\s*(.*)")
_EXCLUDE_KEYWORDS = ["昵称", "微信号", "地区", "发消息", "音视频通话"]

def _extract_friend_data(
    search_region=None,
    settings_icon_path=None,
    settings_config=None,
    use_existing_snapshot=False,
    image_input=None
) -> Optional[Dict[str, str]]:
    """提取好友备注名、微信ID和地区（优化版）

    新逻辑：
    1. 单锚点定位：只寻找 friend_settings_icon（三点图标）作为参考点
    2. 大区域切片：以锚点为基准，左侧向左225px，顶部向下80px，定义一个矩形区域
    3. 仅调用一次 OCR 获取该区域全部文本
    4. 通过正则和逻辑提取微信号、地区、名字

    Args:
        search_region: 可选的搜索区域，避免重复查找窗口
        settings_icon_path: 可选的图标路径，避免重复计算
        settings_config: 可选的图标配置，避免重复获取
        use_existing_snapshot: 是否使用已存在的快照（在遍历时使用）
        image_input: 可选的图片对象，如果提供则直接使用，避免重新截图

    Returns:
        Optional[Dict[str, str]]: 包含 'remark_name'、'wxid' 和 'area' 的字典，失败返回None
    """
    try:
        # 准备阶段：只在第一次调用时执行（如果未提供参数）
        if settings_icon_path is None:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            settings_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/friend_settings_icon"))

        if settings_config is None:
            settings_config = _get_icon_config("friend_settings_icon")

        # 获取微信窗口区域（如果未提供）
        if search_region is None:
            candidates = window_manager.find_windows_by_features(
                process_names=['wechat', '微信', 'weixin'],
                main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
                title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
                blacklisted_classes=['Chrome_WidgetWin'],
                min_size=(0, 0)
            )

            if not candidates:
                print("✗ 未找到微信窗口")
                return None

            hwnd = candidates[0][0]
            window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
            search_region = (
                window_region['left'], window_region['top'],
                window_region['width'], window_region['height']
            ) if window_region else None

        # 单锚点定位：只寻找 friend_settings_icon（三点图标）
        settings_icon_location = image_manager.find_image(
            image_path=settings_icon_path,
            target_name="好友设置图标",
            region=search_region,
            screenshot=image_input,  # 直接传入外部截图（如果有）
            confidence_threshold=settings_config["conf"],
            tolerance=settings_config["tol"]
        )

        if not settings_icon_location:
            return None

        # 大区域切片：以锚点为基准，左侧向左225px，顶部向下80px
        anchor_left = settings_icon_location['left']
        anchor_top = settings_icon_location['top']
        
        # 计算OCR区域：左侧向左225px，顶部向下80px
        ocr_left = anchor_left - 225
        ocr_top = anchor_top
        ocr_width = 225
        ocr_height = 80

        # 确保区域不超出窗口边界
        if ocr_left < 0:
            ocr_left = 0

        ocr_region = (ocr_left, ocr_top, ocr_width, ocr_height)

        # 仅调用一次 OCR 获取该区域全部文本
        ocr_text = image_manager.perform_ocr(
            image_input=image_input,
            region=ocr_region,
            scale_factor=1.0,
            use_blur=False
        )

        if not ocr_text:
            return None

        # 文本行处理：将 OCR 结果按行分割，并剔除空行
        lines = [line.strip() for line in ocr_text.split('\n') if line.strip()]
        
        # 调试输出：显示 OCR 抓到的内容
        print(f"DEBUG OCR 内容: {lines}")

        # 正则与逻辑提取
        wxid = None
        area = None
        remark_name = None

        # 将所有行合并成一个字符串（因为可能所有信息在一行）
        full_text = ''.join(lines)

        # 微信号 (wxid)：使用预编译的正则表达式
        wxid_match = _WXID_PATTERN.search(full_text)
        if wxid_match:
            wxid = wxid_match.group(1)

        # 地区 (area)：使用预编译的正则表达式
        area_match = _AREA_PATTERN.search(full_text)
        if area_match:
            area = area_match.group(1).strip() or None

        # 名字 (remark_name)：从整行中提取
        # 1. 如果整行中有"昵称："，remark_name 是"昵称："前面的内容
        # 2. 如果整行中没有"昵称："，remark_name 是"微信号："前面的内容
        if "昵称：" in full_text or "昵称:" in full_text:
            # 有"昵称："，取"昵称："前面的内容
            nickname_pattern = re.compile(r"昵称[:：]")
            match = nickname_pattern.search(full_text)
            if match:
                remark_name = full_text[:match.start()].strip()
        elif "微信号：" in full_text or "微信号:" in full_text:
            # 没有"昵称："，取"微信号："前面的内容
            wxid_pattern = re.compile(r"微信号[:：]")
            match = wxid_pattern.search(full_text)
            if match:
                remark_name = full_text[:match.start()].strip()
        else:
            # 既没有"昵称："也没有"微信号："，取整行作为 remark_name
            remark_name = full_text.strip()

        # 健壮性处理：如果提取不到名字，尝试用 wxid 作为名字兜底
        if not remark_name and wxid:
            remark_name = wxid

        # 仅在同时缺失名字和微信号时才返回 None
        if not remark_name and not wxid:
            return None

        # 构建结果字典
        return {
            "remark_name": remark_name,
            "wxid": wxid,
            "area": area  # 如果没有地区字段，area 为 None
        }

    except Exception as e:
        print(f"✗ 提取好友信息失败: {e}")
        return None


def _get_image_hash(image):
    """计算图片的 MD5 哈希值（用于快照对比，高性能优化版）
    
    优化策略：
    1. 将图片缩小到 8x8 像素（减少计算量）
    2. 转换为灰度图（减少数据量）
    3. 直接计算像素数组的哈希值（避免 PNG 编码开销）
    
    Args:
        image: PIL Image 对象
    
    Returns:
        str: 图片的 MD5 哈希值
    """
    try:
        from PIL import Image
        import numpy as np
        
        # 1. 缩小到 8x8 像素（大幅减少计算量）
        small_image = image.resize((8, 8), Image.Resampling.LANCZOS)
        
        # 2. 转换为灰度图（减少数据量）
        gray_image = small_image.convert('L')
        
        # 3. 转换为 numpy 数组并计算哈希（直接使用像素数据，避免 PNG 编码）
        pixel_array = np.array(gray_image, dtype=np.uint8)
        
        # 4. 计算 MD5 哈希值
        md5_hash = hashlib.md5(pixel_array.tobytes()).hexdigest()
        return md5_hash
    except Exception as e:
        print(f"⚠ 计算图片哈希失败: {e}")
        return None


def _consumer_thread(
    image_queue: queue.Queue,
    raw_results: list,
    lock: threading.Lock,
    search_region,
    settings_icon_path,
    settings_config
):
    """消费者线程：从队列获取截图并提取信息
    
    Args:
        image_queue: 截图队列
        raw_results: 线程安全的结果列表
        lock: 线程锁
        search_region: 搜索区域
        settings_icon_path: 图标路径
        settings_config: 图标配置
    """
    while True:
        try:
            # 从队列获取截图（阻塞等待）
            snapshot = image_queue.get(timeout=1.0)
            
            # 收到停止信号
            if snapshot is None:
                image_queue.task_done()
                break
            
            # 提取好友信息（传入截图对象）
            result = _extract_friend_data(
                search_region=search_region,
                settings_icon_path=settings_icon_path,
                settings_config=settings_config,
                image_input=snapshot
            )
            
            # 如果返回 None，说明是系统账号或加载残影，直接丢弃
            if result:
                # 将结果存入线程安全列表
                with lock:
                    raw_results.append(result)
                    remark_name = result.get("remark_name", "")
                    wxid = result.get("wxid", "")
                    area = result.get("area")
                    area_str = f", 地区='{area}'" if area else ", 地区=None"
                    print(f"✓ 已提取联系人: 备注名='{remark_name}', 微信ID='{wxid}'{area_str} (共 {len(raw_results)} 个)")
            
            image_queue.task_done()
            
        except queue.Empty:
            continue
        except Exception as e:
            print(f"✗ 消费者线程错误: {e}")
            image_queue.task_done()


@keyword("遍历联系人列表并提取信息")
def traverse_contacts_list() -> List[Dict[str, str]]:
    """遍历联系人列表并提取所有联系人信息（高性能异步处理模式）

    生产者-消费者模式：
    1. 生产者（主线程）：极速翻页和抓图，通过像素哈希判断触底
    2. 消费者（后台线程）：处理 OCR 识别，跳过特殊账号
    3. 数据去重：按 wxid 去重汇总

    Returns:
        List[Dict[str, str]]: 所有提取到的联系人信息列表，每个元素包含 'remark_name'、'wxid' 和 'area'（可选）
    """
    print("开始遍历联系人列表并提取信息（高性能异步模式）...")
    
    # 提前准备窗口信息和配置（只执行一次）
    candidates = window_manager.find_windows_by_features(
        process_names=['wechat', '微信', 'weixin'],
        main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
        title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
        blacklisted_classes=['Chrome_WidgetWin'],
        min_size=(0, 0)
    )
    
    if not candidates:
        print("✗ 未找到微信窗口")
        return []
    
    hwnd = candidates[0][0]
    window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
    search_region = (
        window_region['left'], window_region['top'],
        window_region['width'], window_region['height']
    ) if window_region else None
    
    # 提前准备图标路径和配置（只执行一次）
    script_dir = os.path.dirname(os.path.abspath(__file__))
    settings_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/friend_settings_icon"))
    settings_config = _get_icon_config("friend_settings_icon")
    
    # 步骤1：获取第一个图标位置，确定OCR区域
    print("正在定位第一个联系人图标，确定OCR区域...")
    

    first_icon_location = image_manager.find_image(
        image_path=settings_icon_path,
        target_name="好友设置图标",
        region=search_region,
        confidence_threshold=settings_config["conf"],
        tolerance=settings_config["tol"]
    )
    
    if not first_icon_location:
        print("✗ 未找到好友设置图标，无法确定OCR区域")
        return []
    
    # 计算OCR区域（用于快照对比）
    anchor_left = first_icon_location['left']
    anchor_top = first_icon_location['top']
    ocr_left = anchor_left - 225
    ocr_top = anchor_top
    ocr_width = 225
    ocr_height = 80
    
    if ocr_left < 0:
        ocr_left = 0
    
    ocr_region = (ocr_left, ocr_top, ocr_width, ocr_height)
    print(f"✓ OCR区域已确定: 左={ocr_left}, 上={ocr_top}, 宽={ocr_width}, 高={ocr_height}")
    
    # 步骤2：创建共享队列和线程安全列表
    image_queue = queue.Queue()
    raw_results = []
    results_lock = threading.Lock()
    
    # 步骤3：启动多个消费者线程（并发处理）
    NUM_CONSUMERS = 5  # 并发线程数，可根据 API 性能调整
    consumers = []
    for i in range(NUM_CONSUMERS):
        consumer = threading.Thread(
            target=_consumer_thread,
            args=(image_queue, raw_results, results_lock, search_region, settings_icon_path, settings_config),
            daemon=True,
            name=f"OCR-Consumer-{i+1}"  # 线程命名，便于调试
        )
        consumer.start()
        consumers.append(consumer)
    print(f"✓ 已启动 {NUM_CONSUMERS} 个消费者线程并发处理 OCR 请求")
    
    # 步骤4：生产者主循环
    from PIL import Image  # 在循环开始前引入 Image 模块
    
    previous_hash = None
    consecutive_same_hash_count = 0
    snapshot_count = 0
    STOP_THRESHOLD = 3  # 连续5帧相同则停止
    
    try:
        while True:
            # 极速捕获：获取全屏截图
            full_snapshot = image_manager.take_screenshot()
            if full_snapshot is None:
                print("✗ 无法获取截图")
                break
            
            # 处理截图：如果是路径字符串，需要打开图片；如果是 PIL Image，直接使用
            try:
                # 判断 full_snapshot 的类型并处理
                if isinstance(full_snapshot, str):
                    # 是文件路径，使用 with 块打开图片（确保资源自动释放）
                    with Image.open(full_snapshot) as img_obj:
                        # 在 Context 中裁剪OCR区域用于哈希对比
                        ocr_snapshot = img_obj.crop((
                            ocr_region[0],
                            ocr_region[1],
                            ocr_region[0] + ocr_region[2],
                            ocr_region[1] + ocr_region[3]
                        ))
                        
                        # 确保裁剪后的图片数据完全加载到内存（避免 with 块结束后失效）
                        ocr_snapshot.load()
                        
                        # 触底判定：计算当前快照的哈希值（在 with 块内完成）
                        current_hash = _get_image_hash(ocr_snapshot)
                elif hasattr(full_snapshot, 'crop'):
                    # 是 PIL Image 对象，直接使用（无需 with 块）
                    ocr_snapshot = full_snapshot.crop((
                        ocr_region[0],
                        ocr_region[1],
                        ocr_region[0] + ocr_region[2],
                        ocr_region[1] + ocr_region[3]
                    ))
                    
                    # 触底判定：计算当前快照的哈希值
                    current_hash = _get_image_hash(ocr_snapshot)
                else:
                    # 未知类型，尝试转换
                    print(f"⚠️ 未知的截图类型: {type(full_snapshot)}，尝试转换...")
                    if isinstance(full_snapshot, str):
                        with Image.open(full_snapshot) as img_obj:
                            ocr_snapshot = img_obj.crop((
                                ocr_region[0],
                                ocr_region[1],
                                ocr_region[0] + ocr_region[2],
                                ocr_region[1] + ocr_region[3]
                            ))
                            current_hash = _get_image_hash(ocr_snapshot)
                    else:
                        # 尝试从 numpy 数组转换
                        import numpy as np
                        img_obj = Image.fromarray(np.array(full_snapshot))
                        ocr_snapshot = img_obj.crop((
                            ocr_region[0],
                            ocr_region[1],
                            ocr_region[0] + ocr_region[2],
                            ocr_region[1] + ocr_region[3]
                        ))
                        current_hash = _get_image_hash(ocr_snapshot)
                        img_obj.close()  # 手动释放资源
                
                # 哈希值比较逻辑（ocr_snapshot 和 current_hash 在 with 块外仍可使用）
                if current_hash is None:
                    # 哈希计算失败，继续处理
                    pass
                elif previous_hash is not None and current_hash == previous_hash:
                    # 哈希值相同，计数加1
                    consecutive_same_hash_count += 1
                    if consecutive_same_hash_count >= STOP_THRESHOLD:
                        print(f"✓ 连续 {STOP_THRESHOLD} 帧像素完全一致，判定为滚动到底部")
                        # 发送停止信号（与线程数量相等）
                        for _ in range(NUM_CONSUMERS):
                            image_queue.put(None)
                        break
                else:
                    # 哈希值不同，重置计数
                    consecutive_same_hash_count = 0
                
                previous_hash = current_hash
                
            except Exception as e:
                print(f"✗ 处理截图失败: {e}")
                import traceback
                traceback.print_exc()  # 打印详细错误信息
                break
            
            # 立即入队：将全屏截图放入队列（消费者会自己找图标位置）
            # 注意：如果是字符串路径，直接放入路径；如果是 PIL Image，需要复制或保存
            if isinstance(full_snapshot, str):
                # 是路径，直接放入队列
                image_queue.put(full_snapshot)
            elif hasattr(full_snapshot, 'save'):
                # 是 PIL Image，需要保存为临时文件或直接传递对象
                # 为了保持一致性，我们直接传递对象（消费者会处理）
                image_queue.put(full_snapshot)
            else:
                # 未知类型，尝试放入
                image_queue.put(full_snapshot)
            
            snapshot_count += 1
            
            # 翻页动作：执行向下箭头键
            input_manager.press_shortcut("down", "联系人列表向下箭头键")
            time.sleep(0.05)  # 仅等待0.05秒，极速翻页
            
    except KeyboardInterrupt:
        print("⚠ 用户中断")
        for _ in range(NUM_CONSUMERS):  # 发送与线程数相等的停止信号
            image_queue.put(None)
    except Exception as e:
        print(f"✗ 生产者循环错误: {e}")
        for _ in range(NUM_CONSUMERS):  # 发送与线程数相等的停止信号
            image_queue.put(None)
    
    # 步骤5：等待消费者线程处理完队列中剩余的所有图片
    print(f"等待消费者线程处理剩余任务（已捕获 {snapshot_count} 个快照）...")
    image_queue.join()  # 等待所有任务完成
    
    # 给消费者线程一点时间完成最后的处理
    time.sleep(0.5)
    
    # 步骤6：数据整合与去重（按 wxid 去重）
    print(f"开始数据去重（原始结果数: {len(raw_results)}）...")
    seen_wxids = set()
    friends_list = []
    
    with results_lock:
        for result in raw_results:
            wxid = result.get("wxid")
            if wxid and wxid not in seen_wxids:
                seen_wxids.add(wxid)
                friends_list.append(result)
    
    print(f"遍历完成，共提取到 {len(friends_list)} 个联系人信息（去重后）")
    return friends_list


@keyword("发送联系人数据到后端")
def send_contacts_to_backend(
    contacts_info: List[Dict[str, str]], 
    api_path: str = "/api/wechat/sync_contacts",
    is_full_sync: bool = True,
    account_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """发送联系人数据到后端

    Args:
        contacts_info: 联系人列表，每个元素包含 'remark_name'、'wxid' 和 'area'（可选）
        api_path: API接口路径，默认为 "/api/wechat/sync_contacts"
        is_full_sync: 是否为全量同步，True=RPA全量同步，False=用户手动评分
        account_id: 微信号ID，用于数据隔离，如果提供则会在请求中包含此参数

    Returns:
        Optional[Dict[str, Any]]: 后端响应数据，失败返回None
    """
    # 处理 Robot Framework 可能传递的字符串布尔值
    if isinstance(is_full_sync, str):
        is_full_sync = is_full_sync.lower() in ('true', '1', 'yes')
    elif not isinstance(is_full_sync, bool):
        is_full_sync = bool(is_full_sync)
    
    sync_type = "RPA全量同步" if is_full_sync else "用户手动评分"
    print("📤 [发送联系人数据] 开始发送联系人数据到后端")
    print(f"   联系人数量: {len(contacts_info)}")
    print(f"   同步类型: {sync_type}")
    if account_id:
        print(f"   微信号ID: {account_id}")
    print(f"   API地址: {API_BASE_URL}{api_path}" if API_BASE_URL else "   API地址: (未设置)")
    print("="*60)
    
    if not API_BASE_URL:
        print("❌ [发送联系人数据] API_BASE_URL 未设置，无法发送数据")
        print("   提示: 请先调用 '设置 API 基础 URL' 关键字设置API地址")
        print("="*60 + "\n")
        return None
    
    if not contacts_info:
        print("⚠️ [发送联系人数据] 联系人列表为空，无需发送")
        print("="*60 + "\n")
        return None
    
    # 准备请求数据
    request_data = {
        "contacts_info": contacts_info,
        "count": len(contacts_info),
        "is_full_sync": is_full_sync
    }
    
    # 如果提供了 account_id，添加到请求体中
    if account_id:
        request_data["account_id"] = account_id
    
    # 不重试，只发送一次请求
    try:
        request_start_time = time.time()
        print(f"⏱️ [发送联系人数据] 请求开始，时间: {time.strftime('%H:%M:%S', time.localtime(request_start_time))}")
        
        response = requests.post(
            f"{API_BASE_URL}{api_path}",
            json=request_data,
            timeout=30,
            headers={
                "Content-Type": "application/json"
            }
        )
        
        request_elapsed = time.time() - request_start_time
        print(f"⏱️ [发送联系人数据] 请求耗时: {request_elapsed:.2f}秒")
        print(f"📡 [发送联系人数据] 收到后端响应，状态码: {response.status_code}")
        
        if response.status_code == 200:
            try:
                result = response.json()
                print(f"✅ [发送联系人数据] 发送成功")
                # print(f"   响应内容: {result}")
                print("="*60 + "\n")
                return result
            except ValueError as e:
                print(f"⚠️ [发送联系人数据] 响应不是JSON格式: {e}")
                print(f"   响应文本: {response.text[:200]}")
                print("="*60 + "\n")
                return {"status": "success", "message": "发送成功，但响应格式异常"}
        else:
            print(f"❌ [发送联系人数据] 后端返回错误状态码: {response.status_code}")
            try:
                error_data = response.json()
                print(f"   错误信息: {error_data}")
            except ValueError:
                print(f"   错误文本: {response.text[:200]}")
            print("="*60 + "\n")
            return None
        
    except requests.exceptions.ConnectionError as e:
        print(f"❌ [发送联系人数据] 连接错误: {e}")
        print(f"   无法连接到后端服务: {API_BASE_URL}")
        print(f"   请检查:")
        print(f"   1. 后端服务是否运行")
        print(f"   2. API地址是否正确: {API_BASE_URL}")
        print(f"   3. 端口是否正确")
        print("="*60 + "\n")
        return None
    
    except requests.exceptions.Timeout as e:
        request_elapsed = time.time() - request_start_time if 'request_start_time' in locals() else 0
        print(f"❌ [发送联系人数据] 请求超时: {e}")
        print(f"⏱️ [发送联系人数据] 超时前耗时: {request_elapsed:.2f}秒（超过30秒限制）")
        print("="*60 + "\n")
        return None
    
    except Exception as e:
        request_elapsed = time.time() - request_start_time if 'request_start_time' in locals() else 0
        print(f"❌ [发送联系人数据] 发送失败: {type(e).__name__}: {e}")
        print(f"⏱️ [发送联系人数据] 异常前耗时: {request_elapsed:.2f}秒")
        print("="*60 + "\n")
        return None


@keyword("从后端获取全部联系人数据")
def get_all_contacts_from_backend(
    api_path: str = "/api/wechat/contacts_info"
) -> Optional[List[Dict[str, str]]]:
    """从后端获取全部联系人数据

    Args:
        api_path: API接口路径，默认为 "/api/wechat/contacts_info"

    Returns:
        Optional[List[Dict[str, str]]]: 联系人列表，每个元素包含 'remark_name'、'wxid' 和 'area'，失败返回None
    """
    print("📥 [获取全部联系人数据] 开始从后端获取全部联系人数据")
    print(f"   API地址: {API_BASE_URL}{api_path}" if API_BASE_URL else "   API地址: (未设置)")
    print("="*60)
    
    if not API_BASE_URL:
        print("❌ [获取全部联系人数据] API_BASE_URL 未设置，无法获取数据")
        print("   提示: 请先调用 '设置 API 基础 URL' 关键字设置API地址")
        print("="*60 + "\n")
        return None
    
    # 准备请求参数：设置 limit=0 以获取全部数据
    params = {
        "limit": 0
    }
    
    # 重试机制
    max_retries = 3
    retry_delay = 1.0
    
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                print(f"🔄 [获取全部联系人数据] 重试第 {attempt}/{max_retries-1} 次...")
                time.sleep(retry_delay)
            
            response = requests.get(
                f"{API_BASE_URL}{api_path}",
                params=params,
                timeout=30,
                headers={
                    "Content-Type": "application/json"
                }
            )
            
            print(f"📡 [获取全部联系人数据] 收到后端响应，状态码: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    result = response.json()
                    if result.get("status") == "success":
                        contacts_list = result.get("data", [])
                        total = result.get("total", 0)
                        print(f"✅ [获取全部联系人数据] 获取成功")
                        print(f"   总数: {total}, 返回数量: {len(contacts_list)}")
                        print("="*60 + "\n")
                        return contacts_list
                    else:
                        print(f"⚠️ [获取全部联系人数据] 后端返回错误状态: {result.get('status')}")
                        print(f"   错误信息: {result.get('message', '未知错误')}")
                        print("="*60 + "\n")
                        return None
                except ValueError as e:
                    print(f"⚠️ [获取全部联系人数据] 响应不是JSON格式: {e}")
                    print(f"   响应文本: {response.text[:200]}")
                    print("="*60 + "\n")
                    return None
            else:
                print(f"❌ [获取全部联系人数据] 后端返回错误状态码: {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   错误信息: {error_data}")
                except ValueError:
                    print(f"   错误文本: {response.text[:200]}")
                
                if attempt < max_retries - 1:
                    print(f"   将在 {retry_delay} 秒后重试...")
                else:
                    print("="*60 + "\n")
                    return None
        
        except requests.exceptions.ConnectionError as e:
            print(f"❌ [获取全部联系人数据] 连接错误: {e}")
            print(f"   无法连接到后端服务: {API_BASE_URL}")
            print(f"   请检查:")
            print(f"   1. 后端服务是否运行")
            print(f"   2. API地址是否正确: {API_BASE_URL}")
            print(f"   3. 端口是否正确")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return None
        
        except requests.exceptions.Timeout as e:
            print(f"❌ [获取全部联系人数据] 请求超时: {e}")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return None
        
        except Exception as e:
            print(f"❌ [获取全部联系人数据] 获取失败: {type(e).__name__}: {e}")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return None
    
    print("="*60 + "\n")
    return None


@keyword("从后端获取联系人分数映射")
def get_contacts_scores_from_backend(
    api_path: str = "/api/wechat/contacts_scores",
    account_id: Optional[str] = None
) -> Optional[Dict[str, int]]:
    """从后端极速获取 {wxid: score} 映射表
    
    Args:
        api_path: API接口路径，默认为 "/api/wechat/contacts_scores"
        account_id: 微信号ID，用于数据隔离，如果提供则会在请求中包含此参数
    
    注意：使用返回的字典时，如果某个 wxid 不存在，应使用 scores_dict.get(wxid, 3) 获取默认值 3
    """
    print(f"📥 [获取分数] 开始获取极速分数表: {API_BASE_URL}{api_path}")
    if account_id:
        print(f"   微信号ID: {account_id}")
    
    if not API_BASE_URL:
        return None

    try:
        # 准备请求参数
        params = {}
        if account_id:
            params["account_id"] = account_id
        
        # 极速接口不需要分页参数 limit=0
        response = requests.get(f"{API_BASE_URL}{api_path}", params=params, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            # 拿到的是 { "wxid1": 3, "wxid2": 5 ... }
            scores_dict = result.get("data", {})
            print(f"✅ 获取成功，共 {len(scores_dict)} 条分数记录")
            print(f"   提示: 使用 scores_dict.get(wxid, 3) 获取分数，不存在时默认返回 3")
            return scores_dict
    except Exception as e:
        print(f"❌ 获取分数失败: {e}")
        return None
    
    return None


@keyword("从后端获取活人分数数据")
def get_active_contacts_by_score_from_backend(
    score: int,
    api_path: str = "/api/wechat/contacts_info",
    account_id: Optional[str] = None
) -> Dict[str, Any]:
    """从后端获取指定分数的活人联系人数据
    
    Args:
        score: 分数值，用于过滤联系人
        api_path: API接口路径，默认为 "/api/wechat/contacts_info"
        account_id: 微信号ID，用于数据隔离，如果提供则会在请求中包含此参数
    
    Returns:
        Dict[str, Any]: 完整的响应字典，包含 'status'、'total'、'data' 等字段
            格式: {"status": "success"|"error", "total": int, "data": List[...], "message": str, "error_type": str}
            失败时返回: {"status": "error", "total": 0, "data": [], "message": "错误信息", "error_type": "错误类型"}
    """
    print(f"📥 [获取活人分数数据] 开始获取分数为 {score} 的活人数据")
    if account_id:
        print(f"   微信号ID: {account_id}")
    print(f"   API地址: {API_BASE_URL}{api_path}" if API_BASE_URL else "   API地址: (未设置)")
    print("="*60)
    
    if not API_BASE_URL:
        print("❌ [获取活人分数数据] API_BASE_URL 未设置，无法获取数据")
        print("   提示: 请先调用 '设置 API 基础 URL' 关键字设置API地址")
        print("="*60 + "\n")
        return {
            "status": "error",
            "total": 0,
            "data": [],
            "message": "API_BASE_URL 未设置",
            "error_type": "CONFIG_ERROR"
        }
    
    # 准备请求参数：固定包含 is_active=1（只拿活人），传入的 score，以及 limit=-1 获取全量数据
    params = {
        "is_active": 1,
        "score": score,
        "limit": -1
    }
    
    # 如果提供了 account_id，添加到请求参数中
    if account_id:
        params["account_id"] = account_id
    
    # 重试机制
    max_retries = 3
    retry_delay = 1.0
    
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                print(f"🔄 [获取活人分数数据] 重试第 {attempt}/{max_retries-1} 次...")
                time.sleep(retry_delay)
            
            response = requests.get(
                f"{API_BASE_URL}{api_path}",
                params=params,
                timeout=30,
                headers={
                    "Content-Type": "application/json"
                }
            )
            
            print(f"📡 [获取活人分数数据] 收到后端响应，状态码: {response.status_code}")
            
            if response.status_code == 200:
                try:
                    result = response.json()
                    # 直接返回完整的响应字典，让 Robot Framework 统一判断
                    print(f"✅ [获取活人分数数据] 收到响应")
                    print(f"   状态: {result.get('status')}, 总数: {result.get('total', 0)}, 返回数量: {len(result.get('data', []))}")
                    if result.get('error_type'):
                        print(f"   错误类型: {result.get('error_type')}")
                    if result.get('message'):
                        print(f"   消息: {result.get('message')}")
                    print("="*60 + "\n")
                    return result
                except ValueError as e:
                    print(f"⚠️ [获取活人分数数据] 响应不是JSON格式: {e}")
                    print(f"   响应文本: {response.text[:200]}")
                    print("="*60 + "\n")
                    return {
                        "status": "error",
                        "total": 0,
                        "data": [],
                        "message": f"响应不是JSON格式: {e}",
                        "error_type": "JSON_PARSE_ERROR"
                    }
            else:
                print(f"❌ [获取活人分数数据] 后端返回错误状态码: {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   错误信息: {error_data}")
                    # 如果后端返回了错误格式的 JSON，尝试提取错误信息
                    if isinstance(error_data, dict):
                        error_result = {
                            "status": error_data.get("status", "error"),
                            "total": error_data.get("total", 0),
                            "data": error_data.get("data", []),
                            "message": error_data.get("message", f"HTTP错误: {response.status_code}"),
                            "error_type": error_data.get("error_type", "HTTP_ERROR")
                        }
                        if attempt < max_retries - 1:
                            print(f"   将在 {retry_delay} 秒后重试...")
                        else:
                            print("="*60 + "\n")
                            return error_result
                except ValueError:
                    print(f"   错误文本: {response.text[:200]}")
                    if attempt < max_retries - 1:
                        print(f"   将在 {retry_delay} 秒后重试...")
                    else:
                        print("="*60 + "\n")
                        return {
                            "status": "error",
                            "total": 0,
                            "data": [],
                            "message": f"HTTP错误: {response.status_code}",
                            "error_type": "HTTP_ERROR"
                        }
        
        except requests.exceptions.ConnectionError as e:
            print(f"❌ [获取活人分数数据] 连接错误: {e}")
            print(f"   无法连接到后端服务: {API_BASE_URL}")
            print(f"   请检查:")
            print(f"   1. 后端服务是否运行")
            print(f"   2. API地址是否正确: {API_BASE_URL}")
            print(f"   3. 端口是否正确")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return {
                    "status": "error",
                    "total": 0,
                    "data": [],
                    "message": f"连接错误: {e}",
                    "error_type": "CONNECTION_ERROR"
                }
        
        except requests.exceptions.Timeout as e:
            print(f"❌ [获取活人分数数据] 请求超时: {e}")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return {
                    "status": "error",
                    "total": 0,
                    "data": [],
                    "message": f"请求超时: {e}",
                    "error_type": "TIMEOUT_ERROR"
                }
        
        except Exception as e:
            print(f"❌ [获取活人分数数据] 未知错误: {e}")
            if attempt < max_retries - 1:
                print(f"   将在 {retry_delay} 秒后重试...")
            else:
                print("="*60 + "\n")
                return {
                    "status": "error",
                    "total": 0,
                    "data": [],
                    "message": f"未知错误: {e}",
                    "error_type": "UNKNOWN_ERROR"
                }
    
    print("="*60 + "\n")
    return {
        "status": "error",
        "total": 0,
        "data": [],
        "message": "请求失败，已达到最大重试次数",
        "error_type": "MAX_RETRIES_EXCEEDED"
    }


@keyword("从后端获取待完成任务列表")
def get_pending_tasks_from_backend(
    api_path: str = "/api/tasks/pending",
    account_id: Optional[str] = None
) -> Optional[List[Dict[str, Any]]]:
    """从后端获取待完成任务列表（status='pending'）
    
    Args:
        api_path: API接口路径，默认为 "/api/tasks/pending"
        account_id: 微信号ID，用于数据隔离
    
    Returns:
        Optional[List[Dict[str, Any]]]: 待完成任务列表，每个任务包含 wxid、action、msg 等字段
    """
    print(f"📥 [获取待完成任务] 开始获取待完成任务列表: {API_BASE_URL}{api_path}")
    if account_id:
        print(f"   微信号ID: {account_id}")
    
    if not API_BASE_URL:
        print("❌ [获取待完成任务] API_BASE_URL 未设置")
        return None
    
    try:
        params = {}
        if account_id:
            params["account_id"] = account_id
        
        response = requests.get(f"{API_BASE_URL}{api_path}", params=params, timeout=15)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == 1:
                tasks = result.get("data", [])
                print(f"✅ 获取成功，共 {len(tasks)} 个待完成任务")
                return tasks
            else:
                print(f"❌ [获取待完成任务] 接口返回错误: {result.get('message', '未知错误')}")
                return None
    except Exception as e:
        print(f"❌ [获取待完成任务] 获取失败: {e}")
        return None
    
    return None


@keyword("初始化后端任务表")
def init_tasks_to_backend(
    contacts_info: List[Dict[str, Any]],
    api_path: str = "/api/tasks/init",
    account_id: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """初始化后端任务表
    
    功能：接收全量联系人列表，调用后端接口初始化任务表。
    后端会先清空该账号旧任务，再批量插入状态为 pending 的新记录。
    
    Args:
        contacts_info: 全量联系人列表，每个元素包含 wxid、remark_name 等字段
        api_path: API接口路径，默认为 "/api/tasks/init"
        account_id: 微信号ID，用于数据隔离
    
    Returns:
        Optional[Dict[str, Any]]: 后端响应数据，失败返回None
    """
    print(f"📤 [初始化任务表] 开始初始化后端任务表: {API_BASE_URL}{api_path}")
    print(f"   联系人数量: {len(contacts_info)}")
    if account_id:
        print(f"   微信号ID: {account_id}")
    print("="*60)
    
    if not API_BASE_URL:
        print("❌ [初始化任务表] API_BASE_URL 未设置，无法初始化任务表")
        print("   提示: 请先调用 '设置 API 基础 URL' 关键字设置API地址")
        print("="*60 + "\n")
        return None
    
    if not account_id:
        print("❌ [初始化任务表] account_id 未提供，无法初始化任务表")
        print("   提示: account_id 是必填参数")
        print("="*60 + "\n")
        return None
    
    if not contacts_info:
        print("⚠️ [初始化任务表] 联系人列表为空，无需初始化")
        print("="*60 + "\n")
        return None
    
    try:
        # 准备请求数据（后端期望 account_id 和 tasks）
        request_data = {
            "account_id": account_id,
            "tasks": contacts_info
        }
        
        # 发送 POST 请求
        response = requests.post(
            f"{API_BASE_URL}{api_path}",
            json=request_data,
            timeout=30  # 批量操作可能需要更长时间
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == 1:
                print(f"✅ [初始化任务表] 成功初始化任务表，共 {len(contacts_info)} 条任务")
                print("="*60 + "\n")
                return result
            else:
                error_msg = result.get("message", "未知错误")
                print(f"❌ [初始化任务表] 接口返回错误: {error_msg}")
                print("="*60 + "\n")
                return None
        else:
            print(f"❌ [初始化任务表] HTTP错误: {response.status_code}")
            try:
                error_detail = response.json()
                print(f"   错误详情: {error_detail}")
            except:
                print(f"   响应内容: {response.text[:200]}")
            print("="*60 + "\n")
            return None
            
    except requests.exceptions.Timeout:
        print("❌ [初始化任务表] 请求超时")
        print("="*60 + "\n")
        return None
    except requests.exceptions.ConnectionError:
        print("❌ [初始化任务表] 连接失败，请检查API地址和网络")
        print("="*60 + "\n")
        return None
    except Exception as e:
        print(f"❌ [初始化任务表] 初始化失败: {type(e).__name__}: {e}")
        print("="*60 + "\n")
        return None


@keyword("更新任务进度到后端")
def update_task_progress_to_backend(
    wxid: str,
    status: str = "completed",
    api_path: str = "/api/tasks/update",
    account_id: Optional[str] = None
) -> bool:
    """更新任务进度到后端
    
    Args:
        wxid: 联系人微信ID
        status: 任务状态，默认为 "completed"（已完成），也可以是 "failed"（失败）
        api_path: API接口路径，默认为 "/api/tasks/update"
        account_id: 微信号ID，用于数据隔离（必填）
    
    Returns:
        bool: 更新成功返回True，否则返回False
    """
    if not API_BASE_URL:
        print("❌ [更新任务进度] API_BASE_URL 未设置")
        return False
    
    if not account_id:
        print("❌ [更新任务进度] account_id 未提供，无法更新任务状态")
        return False
    
    try:
        # 后端期望 account_id, wxid, status
        data = {
            "account_id": account_id,
            "wxid": wxid,
            "status": status
        }
        
        response = requests.post(f"{API_BASE_URL}{api_path}", json=data, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == 1:
                print(f"✅ [更新任务进度] 成功更新 {wxid} 的状态为 {status}")
                return True
            else:
                print(f"❌ [更新任务进度] 接口返回错误: {result.get('message', '未知错误')}")
                return False
    except Exception as e:
        print(f"❌ [更新任务进度] 更新失败: {e}")
        return False
    
    return False


@keyword("合并活人数据与后端分数")
def merge_active_contacts_with_scores(
    active_contacts: List[Dict[str, Any]], 
    scores_dict: Optional[Dict[str, int]] = None
) -> List[Dict[str, Any]]:
    """合并活人数据与后端分数
    
    逻辑：以活人为底本，从字典中提取分数并注入
    
    Args:
        active_contacts: 活人联系人列表，每个元素包含 'remark_name'、'wxid' 和 'area'（可选）
        scores_dict: 分数映射字典 {wxid: score}，如果为 None 则使用空字典
    
    Returns:
        List[Dict[str, Any]]: 合并后的联系人列表，每个元素增加了 'score' 字段
    """
    if not scores_dict:
        scores_dict = {}
    
    print(f"🔄 [合并数据] 开始合并活人数据与后端分数")
    print(f"   活人数量: {len(active_contacts)}")
    print(f"   分数记录数: {len(scores_dict)}")
    
    for contact in active_contacts:
        wxid = contact.get("wxid")
        # 1. 对应赋值：查得到用库里的，查不到说明是刚加的新人，用默认3分
        contact["score"] = scores_dict.get(wxid, 3)
        
        # 2. 状态标记（可选）：如果你前端需要展示，可以加个标记
        # contact["is_new"] = wxid not in scores_dict
    
    print(f"✅ [合并数据] 数据合并完成，共准备好 {len(active_contacts)} 条待展示数据")
    return active_contacts




# @keyword("删除微信好友")
# def delete_wechat_friend(wxid: str) -> bool:
#     """根据 wxid 删除微信好友
    
#     Args:
#         wxid: 微信ID
        
#     Returns:
#         bool: 是否删除成功
#     """
#     print(f"\n🗑️ [删除微信好友] 开始处理: wxid={wxid}")
    
#     # 1. 根据 wxid 获取联系人名称
#     contact_name = get_contact_name_by_wxid(wxid)
#     if not contact_name:
#         print(f"❌ [删除微信好友] 无法获取联系人名称，wxid: {wxid}")
#         return False
    
#     # 2. 打开联系人详情页
#     try:
#         from wechat_keywords import click_contact, open_contacts
        
#         # 确保通讯录已打开
#         if not open_contacts():
#             print(f"❌ [删除微信好友] 无法打开通讯录")
#             return False
        
#         # 点击联系人
#         if not click_contact(contact_name):
#             print(f"❌ [删除微信好友] 无法找到联系人: {contact_name}")
#             return False
        
#         time.sleep(1)  # 等待联系人详情页打开
        
#         # 3. 查找并点击删除按钮（需要根据实际UI实现）
#         # TODO: 实现删除好友的具体操作
#         # 这里需要根据微信的实际UI来实现删除操作
#         print(f"⚠️ [删除微信好友] 删除功能待实现，联系人: {contact_name}")
#         print(f"   提示: 需要在联系人详情页中找到删除按钮并点击")
        
#         return False  # 暂时返回 False，等待实现
#     except Exception as e:
#         print(f"❌ [删除微信好友] 删除失败: {e}")
#         return False


@keyword("清除所有截图")
def clear_all_screenshots() -> int:
    """清除当前工作目录下所有文件名包含 'screenshot' 且后缀为 '.png' 的文件
    
    用于清理测试或运行过程中产生的截图文件，释放磁盘空间
    
    Returns:
        int: 成功删除的文件数量
    """
    print("\n🗑️ [清除所有截图] 开始清理截图文件...")
    try:
        deleted_count = image_manager.clear_all_screenshots()
        print(f"✓ [清除所有截图] 清理完成，共删除 {deleted_count} 个文件")
        return deleted_count
    except Exception as e:
        print(f"❌ [清除所有截图] 清理失败: {e}")
        return 0


@keyword("缩小应用窗口")
def minimize_application_window() -> bool:
    """缩小微信窗口（跨平台）
    
    Returns:
        bool: 是否成功缩小窗口
    """
    app_name = "WeChat"
    print(f"\n📦 [缩小应用窗口] 开始缩小 {app_name} 窗口...")
    try:
        success = window_manager.minimize_application(app_name)
        if success:
            print(f"✓ [缩小应用窗口] 成功缩小 {app_name} 窗口")
        else:
            print(f"✗ [缩小应用窗口] 缩小 {app_name} 窗口失败")
        return success
    except Exception as e:
        print(f"❌ [缩小应用窗口] 缩小窗口时发生错误: {e}")
        return False


def _verify_search_result_by_wxid(wxid: str, search_region=None) -> bool:
    """验证搜索结果：通过OCR识别搜索图标下方区域，判断是否有联系人信息
    
    逻辑：
    1. 匹配搜索图标（searching_icon）
    2. 在搜索图标的左下角向下45px，向右45px的区域内进行OCR识别
    3. 检查OCR结果中是否包含联系人相关信息（wxid、备注名等）
    
    Args:
        wxid: 微信ID，用于验证搜索结果
        search_region: 可选的搜索区域，避免重复查找窗口
    
    Returns:
        bool: 如果识别到联系人信息返回True，否则返回False
    """
    try:
        # 准备阶段：获取图标路径和配置
        script_dir = os.path.dirname(os.path.abspath(__file__))
        searching_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/searching_icon"))
        search_config = _get_icon_config("searching_icon")
        
        # 获取微信窗口区域（如果未提供）
        if search_region is None:
            candidates = window_manager.find_windows_by_features(
                process_names=['wechat', '微信', 'weixin'],
                main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
                title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
                blacklisted_classes=['Chrome_WidgetWin'],
                min_size=(0, 0)
            )
            
            if not candidates:
                print("✗ [验证搜索结果] 未找到微信窗口")
                return False
            
            hwnd = candidates[0][0]
            window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
            search_region = (
                window_region['left'], window_region['top'],
                window_region['width'], window_region['height']
            ) if window_region else None
        
        # 匹配搜索图标
        searching_icon_location = image_manager.find_image(
            image_path=searching_icon_path,
            target_name="搜索图标",
            region=search_region,
            confidence_threshold=search_config["conf"],
            tolerance=search_config["tol"]
        )
        
        if not searching_icon_location:
            print("✗ [验证搜索结果] 未找到搜索图标")
            return False
        
        # 计算OCR区域：搜索图标的左下角向下45px，向右45px
        # 图标位置：left, top, width, height
        icon_left = searching_icon_location.get('left', searching_icon_location.get('x', 0))
        icon_top = searching_icon_location.get('top', searching_icon_location.get('y', 0))
        icon_width = searching_icon_location.get('width', 0)
        icon_height = searching_icon_location.get('height', 0)
        
        # 图标左下角坐标
        icon_bottom_left_x = icon_left
        icon_bottom_left_y = icon_top + icon_height
        
        # OCR区域：左下角向下45px，向右45px
        # 区域定义：(left, top, width, height)
        ocr_left = icon_bottom_left_x
        ocr_top = icon_bottom_left_y
        ocr_width = 45
        ocr_height = 45
        
        # 确保区域不超出窗口边界
        if search_region:
            if ocr_left < search_region[0]:
                ocr_left = search_region[0]
            if ocr_top < search_region[1]:
                ocr_top = search_region[1]
            if ocr_left + ocr_width > search_region[0] + search_region[2]:
                ocr_width = search_region[0] + search_region[2] - ocr_left
            if ocr_top + ocr_height > search_region[1] + search_region[3]:
                ocr_height = search_region[1] + search_region[3] - ocr_top
        
        ocr_region = (ocr_left, ocr_top, ocr_width, ocr_height)
        
        print(f"  [验证搜索结果] OCR区域: 左={ocr_left}, 上={ocr_top}, 宽={ocr_width}, 高={ocr_height}")
        
        # 使用 find_text_position 查找"联系人"文字
        text_position = image_manager.find_text_position(
            target_text="联系人",
            region=ocr_region,
            image_input=None,
            scale_factor=2.0,
            use_blur=False
        )
        
        if text_position:
            print(f"  ✓ [验证搜索结果] 识别到联系人信息")
            print(f"    文字位置: 中心点({text_position['center']['x']}, {text_position['center']['y']})")
            print(f"    识别文字: {text_position['raw_text']}")
            return True
        else:
            print(f"  ✗ [验证搜索结果] 未识别到联系人信息")
            return False
        
    except Exception as e:
        print(f"✗ [验证搜索结果] 验证失败: {e}")
        return False


def _search_contact_by_wxid(wxid: str, max_retries: int = 3) -> bool:
    """通过微信ID搜索联系人（私有方法）
    
    功能：打开搜索框，输入微信ID，验证搜索结果是否存在
    
    Args:
        wxid: 微信ID（唯一标识）
        max_retries: 最大重试次数，默认3次
    
    Returns:
        bool: 是否成功搜索到联系人（仅验证搜索结果，不进入聊天窗口）
    """
    print(f"\n🔍 [搜索联系人] 开始搜索微信ID: {wxid}")
    
    # 确保在通讯录页面
    contacts_opened = open_contacts()
    if not contacts_opened:
        print("✗ [搜索联系人] 无法打开通讯录")
        return False
    
    
    # 尝试打开搜索框（使用快捷键 Ctrl+F）
    for attempt in range(max_retries):
        try:
            print(f"  尝试打开搜索框 (第 {attempt + 1}/{max_retries} 次)...")
            
            # 使用快捷键打开搜索框
            search_opened = input_manager.press_shortcut("ctrl+f", "打开搜索框", wait=0.3)
            if not search_opened:
                # 备用方案：尝试点击搜索图标
                print("  快捷键失败，尝试点击搜索图标...")
                # 这里可以添加图像识别搜索图标的逻辑，暂时跳过
                pass
            
            
            # 清空搜索框并输入微信ID
            print(f"  输入微信ID: {wxid}")
            
            # 全选搜索框内容
            input_manager.press_shortcut("ctrl+a", "全选搜索框", wait=0.2)
            time.sleep(0.2)
            
            # 使用剪贴板粘贴微信ID（更可靠）
            input_manager.paste_message_to_field(wxid)
            time.sleep(0.5)  # 等待搜索结果出现
            
            print(f"✓ [搜索联系人] 成功输入搜索内容: {wxid}")
            return True
            
        except Exception as e:
            print(f"  ✗ 尝试 {attempt + 1} 失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                print(f"✗ [搜索联系人] 搜索失败，已尝试 {max_retries} 次")
                return False
    
    return False


def _search_contact_by_name(remark_name: str, max_retries: int = 3) -> bool:
    """通过用户名搜索联系人（私有方法）
    
    功能：打开搜索框，输入用户名（备注名），搜索联系人
    
    Args:
        remark_name: 联系人备注名（用户名）
        max_retries: 最大重试次数，默认3次
    
    Returns:
        bool: 是否成功输入搜索内容
    """
    print(f"\n🔍 [搜索联系人] 开始搜索用户名: {remark_name}")
    
    # 确保在通讯录页面
    contacts_opened = open_contacts()
    if not contacts_opened:
        print("✗ [搜索联系人] 无法打开通讯录")
        return False
    
    time.sleep(0.5)
    
    # 尝试打开搜索框（使用快捷键 Ctrl+F）
    for attempt in range(max_retries):
        try:
            print(f"  尝试打开搜索框 (第 {attempt + 1}/{max_retries} 次)...")
            
            # 使用快捷键打开搜索框
            search_opened = input_manager.press_shortcut("ctrl+f", "打开搜索框", wait=0.3)
            if not search_opened:
                # 备用方案：尝试点击搜索图标
                print("  快捷键失败，尝试点击搜索图标...")
                # 这里可以添加图像识别搜索图标的逻辑，暂时跳过
                pass
            
            time.sleep(0.5)  # 等待搜索框出现
            
            # 清空搜索框并输入用户名
            print(f"  输入用户名: {remark_name}")
            
            # 全选搜索框内容
            input_manager.press_shortcut("ctrl+a", "全选搜索框", wait=0.2)
            time.sleep(0.2)
            
            # 使用剪贴板粘贴用户名（更可靠）
            input_manager.paste_message_to_field(remark_name)
            time.sleep(1.0)  # 等待搜索结果出现
            
            print(f"✓ [搜索联系人] 成功输入搜索内容: {remark_name}")
            return True
            
        except Exception as e:
            print(f"  ✗ 尝试 {attempt + 1} 失败: {e}")
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                print(f"✗ [搜索联系人] 搜索失败，已尝试 {max_retries} 次")
                return False
    
    return False


@keyword("搜索联系人并确定")
def search_contact_and_confirm(wxid: str, remark_name: str, max_retries: int = 3) -> bool:
    """搜索联系人并确定（关键字方法）
    
    逻辑：
    1. 先通过微信ID搜索联系人
    2. 验证搜索结果是否存在
    3. 如果验证成功（返回True），按回车进入聊天窗口
    4. 如果验证失败（返回False），改用用户名搜索，然后按回车
    
    Args:
        wxid: 微信ID（唯一标识）
        remark_name: 联系人备注名（用户名），用于备用搜索
        max_retries: 最大重试次数，默认3次
    
    Returns:
        bool: 是否成功搜索并进入聊天窗口
    """
    print(f"\n🔍 [搜索联系人并确定] 开始搜索: 微信ID={wxid}, 用户名={remark_name}")
    
    # 步骤1：通过微信ID搜索联系人
    print("步骤1: 通过微信ID搜索联系人...")
    search_success = _search_contact_by_wxid(wxid, max_retries)
    
    if not search_success:
        print("✗ [搜索联系人并确定] 通过微信ID搜索失败")
        return False
    
    # 步骤2：验证搜索结果
    print("步骤2: 验证搜索结果...")
    has_result = _verify_search_result_by_wxid(wxid)
    
    if has_result:
        # 步骤3：验证成功，按回车进入聊天窗口
        print("步骤3: 验证成功，按回车进入聊天窗口...")
        input_manager.press_shortcut("enter", "确认选择联系人", wait=0.5)
        print(f"✓ [搜索联系人并确定] 成功通过微信ID搜索并进入聊天窗口: {wxid}")
        return True
    else:
        # 步骤4：验证失败，改用用户名搜索
        print("步骤4: 验证失败，改用用户名搜索...")
        name_search_success = _search_contact_by_name(remark_name, max_retries)
        
        if not name_search_success:
            print("✗ [搜索联系人并确定] 通过用户名搜索失败")
            return False
        
        # 步骤5：用户名搜索成功，按回车进入聊天窗口
        print("步骤5: 用户名搜索成功，按回车进入聊天窗口...")
        input_manager.press_shortcut("enter", "确认选择联系人", wait=0.5)
        print(f"✓ [搜索联系人并确定] 成功通过用户名搜索并进入聊天窗口: {remark_name}")
        return True

@keyword("发送消息")
def send_message(message: str, max_retries: int = 3) -> bool:
    """发送消息（使用通用函数重构）"""
    # ===== 获取窗口信息和计算坐标 =====
    candidates = window_manager.find_windows_by_features(
        process_names=['wechat', '微信', 'weixin'],
        main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
        title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
        blacklisted_classes=['Chrome_WidgetWin'],
        min_size=(0, 0)
    )

    if not candidates:
        print(f"❌ [发送消息] 未找到微信窗口")
        return False

    hwnd = candidates[0][0]
    window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")

    if not window_region:
        print(f"❌ [发送消息] 无法获取窗口坐标")
        return False

    # 计算输入框位置（窗口底部右侧区域，随机值）
    x_min = window_region['left'] + window_region['width'] - 340
    x_max = window_region['left'] + window_region['width'] - 20
    y_min = window_region['top'] + window_region['height'] - 90
    y_max = window_region['top'] + window_region['height'] - 60
    input_x = random.randint(x_min, x_max)
    input_y = random.randint(y_min, y_max)

    # ===== 执行发送消息 =====
    for attempt in range(max_retries):
        try:
            # 点击输入框获得焦点（使用通用方法）
            input_manager.click_at(input_x, input_y, target_name="消息输入框")
            time.sleep(random.uniform(0, 1))

            # 使用通用函数：全选 + 安全粘贴 + 发送
            input_manager.press_shortcut("ctrl+a")  # 全选（自动处理跨平台）
            time.sleep(random.uniform(0, 1))
            
            input_manager.paste_message_to_field(message)  # 安全粘贴（自动处理剪贴板保存/恢复）
            time.sleep(random.uniform(0, 1))  # 等待粘贴完成
            
            # 发送消息
            input_manager.press_shortcut("enter")  # 发送（自动处理跨平台）
            time.sleep(random.uniform(0, 1))  # 等待消息发送完成
            
            return True

        except Exception as e:
            if attempt < max_retries - 1:
                time.sleep(1)
            else:
                print(f"❌ [发送消息] 发送失败: {str(e)}")

    print(f"❌ [发送消息] 消息发送失败，已尝试 {max_retries} 次")
    return False


@keyword("识别当前微信号")
def identify_current_wechat_account(max_retries: int = 3) -> Optional[Dict[str, str]]:
    """识别当前微信号信息
    
    逻辑：
    1. 先匹配 contact_green_icon（绿色通讯录图标），如果匹配到，点击图标中心向上偏移90px的位置
    2. 如果没匹配到，匹配 contact_gray_icon（灰色通讯录图标），如果匹配到，点击图标中心向上偏移90px的位置
    3. 点击后，OCR识别点击位置向右300px、向下80px的矩形区域
    4. 提取名称、微信号、地区，使用与 _extract_friend_data 相同的逻辑
    
    Args:
        max_retries: 最大重试次数，默认3次
    
    Returns:
        Optional[Dict[str, str]]: 包含 'remark_name'、'wxid' 和 'area' 的字典，失败返回None
    """
    print("\n🔍 [识别当前微信号] 开始识别当前微信号信息...")
    
    # 准备阶段：定义图标路径和配置
    script_dir = os.path.dirname(os.path.abspath(__file__))
    green_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_green_icon"))
    gray_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/contact_gray_icon"))
    
    green_config = _get_icon_config("contact_green_icon")
    gray_config = _get_icon_config("contact_gray_icon")
    
    # 获取微信窗口区域作为搜索区域
    candidates = window_manager.find_windows_by_features(
        process_names=['wechat', '微信', 'weixin'],
        main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
        title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
        blacklisted_classes=['Chrome_WidgetWin'],
        min_size=(0, 0)
    )
    
    if not candidates:
        print("✗ [识别当前微信号] 未找到微信窗口")
        return None
    
    hwnd = candidates[0][0]
    window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")
    search_region = (
        window_region['left'], window_region['top'],
        window_region['width'], window_region['height']
    ) if window_region else None
    
    # 步骤1：尝试匹配绿色聊天图标
    icon_location = None
    icon_name = None
    
    for attempt in range(max_retries):
        print(f"  尝试匹配通讯录图标 (第 {attempt + 1}/{max_retries} 次)...")
        
        # 先尝试匹配绿色图标
        green_location = image_manager.find_image(
            image_path=green_icon_path,
            target_name="绿色通讯录图标",
            region=search_region,
            confidence_threshold=green_config["conf"],
            tolerance=green_config["tol"]
        )
        
        if green_location:
            icon_location = green_location
            icon_name = "绿色通讯录图标"
            print(f"  ✓ 匹配到绿色通讯录图标，位置: ({icon_location['x']}, {icon_location['y']})")
            break
        
        # 如果绿色图标没匹配到，尝试匹配灰色图标
        gray_location = image_manager.find_image(
            image_path=gray_icon_path,
            target_name="灰色通讯录图标",
            region=search_region,
            confidence_threshold=gray_config["conf"],
            tolerance=gray_config["tol"]
        )
        
        if gray_location:
            icon_location = gray_location
            icon_name = "灰色通讯录图标"
            print(f"  ✓ 匹配到灰色通讯录图标，位置: ({gray_location['x']}, {gray_location['y']})")
            break
        
        if icon_location:
            break
        
        if attempt < max_retries - 1:
            print(f"  ✗ 未匹配到通讯录图标，等待后重试...")
            time.sleep(1)
    
    if not icon_location:
        print("✗ [识别当前微信号] 未找到通讯录图标（绿色或灰色）")
        return None
    
    # 步骤2：计算点击位置（图标中心向上偏移90px）
    icon_x = icon_location.get('x', icon_location.get('left', 0))
    icon_y = icon_location.get('y', icon_location.get('top', 0))
    icon_width = icon_location.get('width', 0)
    icon_height = icon_location.get('height', 0)
    
    # 图标中心坐标
    icon_center_x = icon_x + icon_width // 2
    icon_center_y = icon_y + icon_height // 2
    
    # 点击位置：图标中心向上偏移90px
    click_x = icon_center_x - 10
    click_y = icon_center_y - 105
    
    # 确保点击位置在窗口范围内
    if window_region:
        if click_y < window_region['top']:
            click_y = window_region['top'] + 10  # 如果超出上边界，稍微向下调整
    
    print(f"  计算点击位置: 图标中心({icon_center_x}, {icon_center_y}) -> 点击位置({click_x}, {click_y})")
    
    # 步骤3：点击计算出的位置
    click_success = input_manager.click_at(
        x=click_x,
        y=click_y,
        target_name=f"{icon_name}上方90px位置"
    )
    
    if not click_success:
        print("✗ [识别当前微信号] 点击失败")
        return None
    
    print(f"  ✓ 成功点击位置: ({click_x}, {click_y})")
    # time.sleep(1.0)  # 等待界面响应
    
    # 步骤4：OCR识别点击位置右侧区域（高度不变）
    # 横向范围：从点击位置右侧 30px 开始，到右侧 300px 结束（即 [click_x+30, click_x+300]）
    # OCR区域定义：(left, top, width, height)
    desired_left = click_x + 30
    desired_right = click_x + 300
    desired_top = click_y
    desired_bottom = click_y + 80
    
    ocr_left = desired_left
    ocr_right = desired_right
    ocr_top = desired_top
    ocr_bottom = desired_bottom
    
    # 确保区域不超出窗口边界（同时裁剪左右边界）
    if window_region:
        window_left = window_region['left']
        window_right = window_region['left'] + window_region['width']
        window_top = window_region['top']
        window_bottom = window_region['top'] + window_region['height']
        
        if ocr_left < window_left:
            ocr_left = window_left
        if ocr_right > window_right:
            ocr_right = window_right
        if ocr_top < window_top:
            ocr_top = window_top
        if ocr_bottom > window_bottom:
            ocr_bottom = window_bottom
    
    ocr_width = max(0, ocr_right - ocr_left)
    ocr_height = max(0, ocr_bottom - ocr_top)
    
    ocr_region = (ocr_left, ocr_top, ocr_width, ocr_height)
    print(f"  OCR区域: 左={ocr_left}, 上={ocr_top}, 宽={ocr_width}, 高={ocr_height}")
    
    # 执行OCR识别
    ocr_text = image_manager.perform_ocr(
        image_input=None,
        region=ocr_region,
        scale_factor=1.0,
        use_blur=False
    )
    
    if not ocr_text:
        print("✗ [识别当前微信号] OCR未识别到任何文字")
        return None
    
    # 步骤5：文本行处理：将 OCR 结果按行分割，并剔除空行
    lines = [line.strip() for line in ocr_text.split('\n') if line.strip()]
    
    # 调试输出：显示 OCR 抓到的内容
    print(f"  DEBUG OCR 内容: {lines}")
    
    # 步骤6：正则与逻辑提取（与 _extract_friend_data 相同的逻辑）
    wxid = None
    area = None
    remark_name = None
    
    # 将所有行合并成一个字符串（因为可能所有信息在一行）
    full_text = ''.join(lines)
    
    # 微信号 (wxid)：使用预编译的正则表达式
    wxid_match = _WXID_PATTERN.search(full_text)
    if wxid_match:
        wxid = wxid_match.group(1)
    
    # 地区 (area)：使用预编译的正则表达式
    area_match = _AREA_PATTERN.search(full_text)
    if area_match:
        area = area_match.group(1).strip() or None
    
    # 名字 (remark_name)：从整行中提取
    # 提取"微信号："前面的内容，如果没有"微信号："，取整行作为 remark_name
    if "微信号：" in full_text or "微信号:" in full_text:
        # 有"微信号："，取"微信号："前面的内容
        wxid_pattern = re.compile(r"微信号[:：]")
        match = wxid_pattern.search(full_text)
        if match:
            remark_name = full_text[:match.start()].strip()
    else:
        # 没有"微信号："，取整行作为 remark_name
        remark_name = full_text.strip()
    
    # 健壮性处理：如果提取不到名字，尝试用 wxid 作为名字兜底
    if not remark_name and wxid:
        remark_name = wxid
    
    # 仅在同时缺失名字和微信号时才返回 None
    if not remark_name and not wxid:
        print("✗ [识别当前微信号] 无法提取到名字或微信号")
        return None
    
    # 构建结果字典
    result = {
        "remark_name": remark_name,
        "wxid": wxid,
        "area": area  # 如果没有地区字段，area 为 None
    }
    
    area_str = f", 地区='{area}'" if area else ", 地区=None"
    print(f"✓ [识别当前微信号] 识别成功: 备注名='{remark_name}', 微信ID='{wxid}'{area_str}")
    
    return result


def _split_single_name(remark_name: str) -> str:
    """拆分单个好友名字"""
    # 确保使用全局的re模块，不需要重新导入
    if not remark_name or not isinstance(remark_name, str):
        return remark_name or ""

    original_name = remark_name
    cleaned_name = remark_name

    try:
        # 1. 去除括号及其内容
        cleaned_name = re.sub(r'[【】《》()（）\[\]{}「」]', ' ', cleaned_name)
        cleaned_name = re.sub(r'[（\(].*?[）\)]', '', cleaned_name)
        cleaned_name = re.sub(r'[【《\[{].*?[】》\]}]', '', cleaned_name)

        # 2. 去除分隔符及其后面的内容
        cleaned_name = re.split(r'[:：;；\-——~～·]', cleaned_name)[0]

        # 3. 去除电话号码和纯数字
        cleaned_name = re.sub(r'1[3-9]\d{9}', '', cleaned_name)
        cleaned_name = re.sub(r'\d{6,}', '', cleaned_name)
        cleaned_name = re.sub(r'\d{3,4}[-_]\d{4,}', '', cleaned_name)

        # 4. 去除常见职业关键词
        profession_keywords = [
            '销售', '客服', '经理', '总监', '顾问', '老师', '医师', '医生', '护士',
            '工程师', '设计师', '程序员', '运营', '市场', '会计', '财务', '律师',
            '助理', '专员', '主管', '主任', '代表', '顾问', '专家', '师傅', '司机',
            '老板', '总', '处', '局', '科', '部', '员', '师', '长', '生'
        ]
        for keyword in profession_keywords:
            cleaned_name = cleaned_name.replace(keyword, '')

        # 5. 去除公司/机构关键词
        company_keywords = [
            '公司', '科技', '有限', '集团', '工作室', '中心', '医院', '诊所',
            '口腔', '美容', '美发', '教育', '培训', '学校', '机构', '事务所',
            '厂', '店', '铺', '行', '馆', '吧', '网', '平台', '企业', '实业',
            '贸易', '商贸', '商务', '信息', '技术', '服务', '咨询', '管理'
        ]
        for keyword in company_keywords:
            cleaned_name = cleaned_name.replace(keyword, '')

        # 6. 去除地名前缀
        location_prefixes = [
            '北京', '上海', '广州', '深圳', '杭州', '成都', '重庆', '武汉', '南京',
            '天津', '西安', '郑州', '青岛', '济南', '大连', '沈阳', '哈尔滨',
            '长沙', '福州', '厦门', '宁波', '苏州', '无锡', '常州', '合肥',
            '南昌', '南宁', '昆明', '贵阳', '兰州', '银川', '西宁', '乌鲁木齐',
            '河北', '河南', '山东', '山西', '陕西', '甘肃', '青海', '四川',
            '贵州', '云南', '湖南', '湖北', '江西', '安徽', '江苏', '浙江',
            '福建', '广东', '广西', '海南', '辽宁', '吉林', '黑龙江',
            '内蒙古', '宁夏', '新疆', '西藏', '香港', '澳门', '台湾'
        ]

        for location in location_prefixes:
            if cleaned_name.startswith(location):
                cleaned_name = cleaned_name[len(location):]
                break

        # 7. 去除广告词
        ad_keywords = [
            '广告', '推广', '代理', '加盟', '批发', '零售', '代购', '接单',
            '招租', '出租', '转让', '出售', '求购', '招聘', '求职', '兼职',
            '全职', '合作', '招商', '诚聘', '高薪', '急聘', '热销', '爆款',
            '特价', '优惠', '折扣', '促销', '清仓', '新品', '正品', '代发',
            '专营', '专卖', '特供', '定制', '包邮', '秒杀', '活动', '体验'
        ]
        for keyword in ad_keywords:
            cleaned_name = cleaned_name.replace(keyword, '')

        # 8. 去除特殊字符和空格
        cleaned_name = re.sub(r'[^\u4e00-\u9fa5a-zA-Z]', '', cleaned_name)

        # 9. 提取连续中文字符
        chinese_pattern = r'[\u4e00-\u9fa5]{2,4}'
        chinese_matches = re.findall(chinese_pattern, cleaned_name)

        if chinese_matches:
            suitable_matches = [m for m in chinese_matches if 2 <= len(m) <= 3]
            if suitable_matches:
                core_name = suitable_matches[0]
            else:
                core_name = chinese_matches[0]
            return core_name

        # 10. 如果没有匹配到，尝试其他策略
        all_chinese_chars = re.findall(r'[\u4e00-\u9fa5]', cleaned_name)
        if all_chinese_chars:
            if 1 <= len(all_chinese_chars) <= 6:
                core_name = ''.join(all_chinese_chars)
                return core_name

        # 11. 如果还是没有提取到，使用简化名称
        cleaned_name = re.sub(r'\s+', '', cleaned_name)
        if cleaned_name:
            core_name = cleaned_name[:3] if len(cleaned_name) > 3 else cleaned_name
            return core_name

        # 12. 如果所有方法都失败，返回原始名字的前2个字符
        core_name = original_name[:2] if len(original_name) > 2 else original_name
        return core_name

    except Exception as e:
        print(f"拆分名字时出错: {e}")
        # 出错时返回原始名字的前2个字符
        return original_name[:2] if len(original_name) > 2 else original_name

def _split_batch_names(friends_list, add_cleaned_field: bool = True):
    """批量拆分好友名字"""
    if not friends_list:
        print("好友列表为空")
        return friends_list

    result_list = []

    for friend in friends_list:
        if not isinstance(friend, dict):
            result_list.append(friend)
            continue

        new_friend = friend.copy()
        remark_name = friend.get("remark_name", "")
        
        if not remark_name:
            cleaned_name = ""
        else:
            cleaned_name = _split_single_name(remark_name)

        if add_cleaned_field:
            new_friend["cleaned_name"] = cleaned_name

        result_list.append(new_friend)

    return result_list

@keyword("好友名字拆分")
def split_friend_name(remark_input, add_cleaned_field: bool = True):
    """拆分好友微信名，提取核心称呼（支持单个和批量处理）"""
    # 这里已经不需要再导入re，因为已经在文件顶部导入了

    if isinstance(remark_input, str):
        return _split_single_name(remark_input)
    elif isinstance(remark_input, list):
        return _split_batch_names(remark_input, add_cleaned_field)
    else:
        print(f"不支持的类型: {type(remark_input)}")
        return remark_input


@keyword("点击右上角更多选项")
def click_top_right_more_options(max_retries: int = 3) -> Dict[str, Any]:
    """点击聊天页面右上角的【…】标识

    使用精确的图形识别定位【…】按钮

    Args:
        max_retries: 最大重试次数

    Returns:
        Dict[str, Any]: 包含操作结果的字典
    """
    print("🖱️ [点击右上角更多选项] 开始")

    result = {
        "success": False,
        "message": "",
        "method_used": "",
        "location": None
    }

    try:
        # 获取微信窗口区域
        candidates = window_manager.find_windows_by_features(
            process_names=['wechat', '微信', 'weixin'],
            main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
            title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
            blacklisted_classes=['Chrome_WidgetWin'],
            min_size=(0, 0)
        )

        if not candidates:
            result["message"] = "未找到微信窗口"
            return result

        hwnd = candidates[0][0]
        window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")

        if not window_region:
            result["message"] = "无法获取窗口区域"
            return result

        # 定义【…】按钮的可能位置区域（聊天窗口右上角）
        # 【…】按钮通常在聊天窗口标题栏的右侧
        window_title_height = 30  # 标题栏高度
        chat_title_height = 40  # 聊天标题区域高度
        total_top_height = window_title_height + chat_title_height

        # 搜索区域：窗口右上角100x100区域
        search_region = (
            window_region['left'] + window_region['width'] - 150,  # 右侧150px内
            window_region['top'] + total_top_height,  # 标题栏下方
            100,  # 宽度100px
            60  # 高度60px
        )

        print(f"  搜索区域: left={search_region[0]}, top={search_region[1]}, "
              f"width={search_region[2]}, height={search_region[3]}")

        # 方法1: 使用【…】图标图片识别
        script_dir = os.path.dirname(os.path.abspath(__file__))

        # 尝试多个可能的图标文件名
        more_icon_files = [
            "more_options_icon",
            "chat_more_icon",
            "three_dots_icon",
            "ellipsis_icon"
        ]

        found_location = None
        used_icon = ""

        for icon_file in more_icon_files:
            icon_path = os.path.normpath(os.path.join(script_dir, f"../resources/images/{icon_file}"))
            if not os.path.exists(icon_path + ".png") and not os.path.exists(icon_path + ".jpg"):
                print(f"  图标文件不存在: {icon_file}")
                continue

            print(f"  尝试使用图标: {icon_file}")

            # 使用较宽松的匹配配置
            config = _get_icon_config("default")

            # 降低置信度要求，因为【…】图标可能在不同聊天界面有微小差异
            adjusted_conf = [0.85, 0.75, 0.65]  # 比默认稍低
            adjusted_tol = [0.2, 0.3, 0.4]  # 比默认稍宽松

            try:
                location = image_manager.find_image(
                    image_path=icon_path,
                    target_name=f"右上角【…】图标({icon_file})",
                    region=search_region,
                    confidence_threshold=adjusted_conf,
                    tolerance=adjusted_tol
                )

                if location:
                    found_location = location
                    used_icon = icon_file
                    print(f"  ✓ 使用图标 {icon_file} 找到【…】按钮")
                    break
            except Exception as e:
                print(f"  ✗ 图标 {icon_file} 识别出错: {e}")
                continue

        # 方法2: 如果找不到标准图标，尝试OCR识别【…】文字
        if not found_location:
            print("  ⚠️ 未找到图标，尝试OCR识别")

            desktop = image_manager._get_desktop_instance()
            if desktop:
                screenshot = desktop.take_screenshot()

                # OCR识别搜索区域
                ocr_text = image_manager.perform_ocr(
                    image_input=screenshot,
                    region=search_region,
                    scale_factor=2.0,
                    use_blur=True
                )

                if ocr_text:
                    print(f"  OCR识别结果: {ocr_text}")

                    # 查找包含"…"或"更多"的文字
                    lines = ocr_text.split('\n')
                    for i, line in enumerate(lines):
                        if '…' in line or '更多' in line or '···' in line:
                            print(f"  ✓ OCR找到【…】相关文字: {line}")

                            # 计算点击位置（大致在识别区域的中心）
                            click_x = search_region[0] + search_region[2] // 2
                            click_y = search_region[1] + search_region[3] // 2

                            found_location = {
                                "x": click_x,
                                "y": click_y,
                                "left": search_region[0],
                                "top": search_region[1],
                                "width": search_region[2],
                                "height": search_region[3]
                            }
                            used_icon = "OCR识别"
                            break

        # 最终点击
        if found_location:
            print(f"  ✓ 找到【…】按钮，位置: ({found_location['x']}, {found_location['y']})")
            print(f"    区域: 左上角({found_location['left']}, {found_location['top']}), "
                  f"大小: {found_location['width']}x{found_location['height']}")

            # ============================================
            # 关键调整：将点击位置向上移动10-15像素
            # ============================================
            adjust_y_offset = -15  # 向上调整15像素


            # 点击【…】按钮（使用调整后的位置）
            click_x = found_location["x"]
            click_y = found_location["y"] + adjust_y_offset  # 关键调整

            success = input_manager.click_at(
                x=click_x,
                y=click_y,
                target_name="右上角【…】按钮"
            )

            if success:
                result["success"] = True
                result["message"] = f"成功点击右上角【…】按钮 (使用: {used_icon}, 调整: {adjust_y_offset}px)"
                result["method_used"] = used_icon
                result["location"] = {"x": click_x, "y": click_y, "original_y": found_location["y"]}
                print(f"  ✓ 成功点击【…】按钮，位置调整: {adjust_y_offset}px")
            else:
                result["message"] = "点击【…】按钮失败"
                print("  ✗ 点击【…】按钮失败")
        else:
            # 备用方案：使用固定位置（根据窗口大小计算）
            print("  ⚠️ 所有识别方法失败，使用计算位置")

            # ============================================
            # 关键调整：将计算位置向上移动10-15像素
            # ============================================
            # 计算【…】按钮的可能位置
            # 通常在窗口右上角，距离右边约30px，距离顶部约标题栏高度+30px
            backup_x = window_region['left'] + window_region['width'] - 40
            backup_y = window_region['top'] + 55  # 从70改为55，向上移动15像素

            print(f"  点击计算位置: ({backup_x}, {backup_y})")


            success = input_manager.click_at(
                x=backup_x,
                y=backup_y,
                target_name="【…】计算位置"
            )

            if success:
                result["success"] = True
                result["message"] = "成功点击【…】计算位置"
                result["method_used"] = "计算位置"
                result["location"] = {"x": backup_x, "y": backup_y}
                print("  ✓ 成功点击【…】计算位置")
            else:
                result["message"] = "点击【…】计算位置失败"
                print("  ✗ 点击【…】计算位置失败")

    except Exception as e:
        result["message"] = f"点击右上角更多选项失败: {str(e)}"
        print(f"  ✗ 点击【…】按钮失败: {e}")
        import traceback
        traceback.print_exc()

    return result


@keyword("点击用户头像")
def click_user_avatar(max_retries: int = 3, remark_name: str = "") -> Dict[str, Any]:
    """在弹出菜单中点击用户头像

    通过识别添加按钮图标，然后点击其左上方区域

    Args:
        max_retries: 最大重试次数
        remark_name: 用户备注名（可选，用于备用识别）

    Returns:
        Dict[str, Any]: 包含操作结果的字典
    """
    print(f"[点击用户头像] 开始")

    result = {
        "success": False,
        "message": "",
        "method_used": "",
        "click_position": None,
        "add_button_position": None,
        "offset_applied": {"x": 0, "y": 0}
    }

    try:
        print("  通过识别添加按钮定位用户头像（往左上调整）")

        # 获取微信窗口区域
        candidates = window_manager.find_windows_by_features(
            process_names=['wechat', '微信', 'weixin'],
            main_classes=['WeChatMainWndForPC', 'WeChatMainWnd', 'WeChat', 'Weixin'],
            title_keywords=['微信', 'WeChat', 'weixin', 'We Chat', 'Weixin'],
            blacklisted_classes=['Chrome_WidgetWin'],
            min_size=(0, 0)
        )

        if not candidates:
            result["message"] = "未找到微信窗口"
            return result

        hwnd = candidates[0][0]
        window_region = window_manager.get_window_region_by_id(win_hwnd=hwnd, mac_app_name="WeChat")

        if not window_region:
            result["message"] = "无法获取窗口区域"
            return result

        # 菜单区域（更精确）
        menu_region = (
            window_region['left'] + int(window_region['width'] * 0.75),  # 右侧25%
            window_region['top'] + 60,  # 顶部下方
            int(window_region['width'] * 0.25),  # 宽度25%
            150  # 高度
        )

        print(f"菜单搜索区域: left={menu_region[0]}, top={menu_region[1]}, "
              f"width={menu_region[2]}, height={menu_region[3]}")

        # 准备添加按钮图标路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        add_icon_path = os.path.normpath(os.path.join(script_dir, "../resources/images/add_friends_icon/add_friends_icon"))

        # 检查图标文件是否存在
        if not os.path.exists(add_icon_path + ".png") and not os.path.exists(add_icon_path + ".jpg"):
            print(f"添加按钮图标文件不存在: {add_icon_path}")
            result["message"] = "添加按钮图标文件不存在"
            return result

        print(f"使用图标: {add_icon_path}")

        # 配置添加按钮图标的识别参数
        add_config = {
            "conf": [0.9, 0.85, 0.8],
            "tol": [0.1, 0.15, 0.2]
        }

        # 查找添加按钮
        add_button_location = None
        for attempt in range(max_retries):
            try:
                print(f"尝试 {attempt + 1}/{max_retries}: 查找添加按钮...")

                location = image_manager.find_image(
                    image_path=add_icon_path,
                    target_name="添加按钮图标",
                    region=menu_region,
                    confidence_threshold=add_config["conf"],
                    tolerance=add_config["tol"]
                )

                if location:
                    add_button_location = location
                    print(f"找到添加按钮，位置: ({location['x']}, {location['y']})")
                    print(f"区域: 左上角({location['left']}, {location['top']}), "
                          f"大小: {location['width']}x{location['height']}")
                    break
                else:
                    print(f"第 {attempt + 1}次未找到添加按钮")

                if attempt < max_retries - 1:
                    time.sleep(0.5)

            except Exception as e:
                print(f"查找添加按钮时出错: {e}")
                if attempt < max_retries - 1:
                    time.sleep(0.5)

        if add_button_location:
            # ============================================
            # 关键修改：往左上调整点击位置
            # ============================================

            # 添加按钮的区域信息
            add_left = add_button_location['left']
            add_top = add_button_location['top']
            add_width = add_button_location['width']
            add_height = add_button_location['height']
            add_center_x = add_button_location['x']
            add_center_y = add_button_location['y']

            print(f"添加按钮区域详细信息:")
            print(f"左边界: {add_left}")
            print(f"上边界: {add_top}")
            print(f"宽度: {add_width}")
            print(f"高度: {add_height}")
            print(f"中心点: ({add_center_x}, {add_center_y})")

            # 计算用户头像的点击位置 - 关键调整部分
            # 往左上调整：向左移动1.2个图标宽度，向上移动半个图标高度

            # 向左偏移量：1.2倍图标宽度
            x_offset = -int(add_width * 1.2)

            # 向上偏移量：0.5倍图标高度
            y_offset = -int(add_height * 0.5)

            # 用户头像的点击位置
            avatar_click_x = add_left + x_offset
            avatar_click_y = add_top + (add_height // 2) + y_offset

            print(f"计算用户头像点击位置（往左上调整）:")
            print(f"原始按钮左边界: {add_left}")
            print(f"原始按钮上边界中点: {add_top + (add_height // 2)}")
            print(f"偏移量: x={x_offset}, y={y_offset}")
            print(f"点击位置: ({avatar_click_x}, {avatar_click_y})")

            # 确保点击位置在菜单区域内
            if avatar_click_x < menu_region[0]:
                print(f"计算的头像位置超出菜单左边界，使用边界值")
                avatar_click_x = menu_region[0] + 10

            if avatar_click_y < menu_region[1]:
                print(f"计算的头像位置超出菜单上边界，使用边界值")
                avatar_click_y = menu_region[1] + 10

            print(f"最终点击位置: ({avatar_click_x}, {avatar_click_y})")


            # 点击用户头像位置
            success = input_manager.click_at(
                x=avatar_click_x,
                y=avatar_click_y,
                target_name="用户头像（往左上调整）"
            )

            if success:
                result["success"] = True
                result["message"] = "成功通过添加按钮定位点击用户头像（往左上调整）"
                result["method_used"] = "添加按钮识别+左上偏移"
                result["click_position"] = {"x": avatar_click_x, "y": avatar_click_y}
                result["add_button_position"] = {
                    "left": add_left,
                    "top": add_top,
                    "width": add_width,
                    "height": add_height,
                    "center_x": add_center_x,
                    "center_y": add_center_y
                }
                result["offset_applied"] = {"x": x_offset, "y": y_offset}
                print("成功点击用户头像")
            else:
                result["message"] = "点击用户头像失败"
                print("点击用户头像失败")
        else:
            # 备用方案：尝试多个位置
            print("未找到添加按钮图标，尝试多个备用位置")

            # 尝试多个不同的偏移位置
            offset_options = [
                {"name": "方案1", "x_offset": -100, "y_offset": -30},
                {"name": "方案2", "x_offset": -120, "y_offset": -40},
                {"name": "方案3", "x_offset": -80, "y_offset": -20},
                {"name": "方案4", "x_offset": -150, "y_offset": -50},
            ]

            for option in offset_options:
                # 以菜单区域中心为基准，往左上调整
                base_x = menu_region[0] + menu_region[2] // 2
                base_y = menu_region[1] + menu_region[3] // 2

                avatar_click_x = base_x + option["x_offset"]
                avatar_click_y = base_y + option["y_offset"]

                print(f"尝试{option['name']}: ({avatar_click_x}, {avatar_click_y})")

                success = input_manager.click_at(
                    x=avatar_click_x,
                    y=avatar_click_y,
                    target_name=f"用户头像（备用{option['name']}）"
                )

                if success:
                    result["success"] = True
                    result["message"] = f"成功通过备用方案点击用户头像（{option['name']}）"
                    result["method_used"] = f"备用方案{option['name']}"
                    result["click_position"] = {"x": avatar_click_x, "y": avatar_click_y}
                    result["offset_applied"] = option
                    print(f"成功点击用户头像")
                    return result

        # 如果所有方法都失败，使用智能固定位置
        print("所有方法失败，使用智能固定位置")

        # 基于窗口大小计算固定位置（往左上调整）
        backup_x = window_region['left'] + int(window_region['width'] * 0.75) - 100  # 往左100px
        backup_y = window_region['top'] + 80  # 稍微靠上

        print(f"点击智能固定位置: ({backup_x}, {backup_y})")

        success = input_manager.click_at(
            x=backup_x,
            y=backup_y,
            target_name="用户头像智能固定位置"
        )

        if success:
            result["success"] = True
            result["message"] = "成功通过智能固定位置点击用户头像"
            result["method_used"] = "智能固定位置"
            result["click_position"] = {"x": backup_x, "y": backup_y}
            print("成功点击用户头像")
        else:
            result["message"] = "点击用户头像失败"
            print("点击用户头像失败")

    except Exception as e:
        result["message"] = f"点击用户头像失败: {str(e)}"
        print(f"点击用户头像失败: {e}")
        import traceback
        traceback.print_exc()

    return result


@keyword("核对好友信息")
def verify_friend_info(
        expected_remark: str,
        expected_wxid: str = "",
        avatar_position: Dict[str, int] = None
) -> Dict[str, Any]:
    """基于头像位置识别用户信息气泡弹窗并核对好友信息

    使用标签列表进行字段分割提取，修复空值处理

    Args:
        expected_remark: 期望的微信名（备注/昵称）
        expected_wxid: 期望的微信号
        avatar_position: 头像点击位置 {'x': int, 'y': int}

    Returns:
        Dict[str, Any]: 包含核对结果的字典
    """
    from robot.api import logger

    result = {
        "success": False,
        "message": "",
        "extracted_info": {
            "remark_name": "",
            "nickname": "",
            "wxid": "",
            "wechat_name_list": [],
            "remark_match": False,
            "nickname_match": False,
            "wxid_match": False,
            "bubble_side": "",
            "bubble_region": None,
            "ocr_text": ""
        }
    }

    try:
        # 1. 检查参数
        if not avatar_position or 'x' not in avatar_position or 'y' not in avatar_position:
            result["message"] = "缺少头像位置参数"
            logger.error(result["message"])
            return result

        avatar_x = avatar_position['x']
        avatar_y = avatar_position['y']

        logger.info(f"[核对好友信息] 开始执行，头像位置: ({avatar_x}, {avatar_y})")
        logger.info(f"期望微信名: '{expected_remark}'")
        logger.info(f"期望微信号: '{expected_wxid}'")

        # 2. 定义标签列表（用于字段拆分）
        tag_list = ["来源", "朋友圈", "视频号", "置顶聊天", "地区", "昵称", "备注", "微信号", "发消息", "查找", "消息免打扰", "个性签名", "电话"]

        # 3. 先尝试左侧气泡，再尝试右侧气泡
        bubble_side = ""
        bubble_region = None
        ocr_text = ""

        # 左侧气泡区域：头像X轴左移315，Y轴向上移动22，宽度282，高度400
        left_region = (
            avatar_x - 315,
            avatar_y - 22,
            282,
            400
        )

        # 右侧气泡区域：头像X轴右移16，Y轴向上移动22，宽度282，高度400
        right_region = (
            avatar_x + 16,
            avatar_y - 22,
            282,
            400
        )

        # 4. 尝试左侧气泡
        logger.info("尝试识别左侧气泡...")
        desktop = image_manager._get_desktop_instance()
        if desktop:
            screenshot = desktop.take_screenshot()
            left_ocr = image_manager.perform_ocr(
                image_input=screenshot,
                region=left_region,
                scale_factor=2.0,
                use_blur=True
            )

            if left_ocr and ("昵称" in left_ocr or "微信号" in left_ocr or "备注" in left_ocr):
                bubble_side = "左侧"
                bubble_region = left_region
                ocr_text = left_ocr
                logger.info("左侧气泡识别成功")
            else:
                # 尝试右侧气泡
                logger.info("左侧未识别到，尝试右侧气泡...")
                right_ocr = image_manager.perform_ocr(
                    image_input=screenshot,
                    region=right_region,
                    scale_factor=2.0
                )

                if right_ocr and ("昵称" in right_ocr or "微信号" in right_ocr or "备注" in right_ocr):
                    bubble_side = "右侧"
                    bubble_region = right_region
                    ocr_text = right_ocr
                    logger.info("右侧气泡识别成功")
                else:
                    result["message"] = "未识别到用户信息气泡弹窗"
                    logger.error(result["message"])
                    return result

        if not ocr_text:
            result["message"] = "气泡弹窗OCR未识别到文本"
            logger.error(result["message"])
            return result

        # 5. 保存气泡信息
        result["extracted_info"]["bubble_side"] = bubble_side
        result["extracted_info"]["bubble_region"] = bubble_region
        result["extracted_info"]["ocr_text"] = ocr_text

        logger.info(f"气泡位置: {bubble_side}")
        logger.info(f"气泡区域: {bubble_region}")
        logger.info(f"OCR文本: {ocr_text}")

        # 6. 使用标签列表进行字段分割提取
        ocr_clean = ocr_text.strip()

        # 初始化提取结果
        extracted_nickname = ""
        extracted_remark = ""
        extracted_wxid = ""

        # 6.1 先提取微信号
        wxid_start = ocr_clean.find("微信号")
        if wxid_start != -1:
            colon_pos = ocr_clean.find("：", wxid_start)
            if colon_pos == -1:
                colon_pos = ocr_clean.find(":", wxid_start)

            if colon_pos != -1:
                wxid_text_start = colon_pos + 1
                wxid_text_end = len(ocr_clean)

                for tag in tag_list:
                    if tag != "微信号":
                        tag_pos = ocr_clean.find(tag, wxid_text_start)
                        if tag_pos != -1 and tag_pos < wxid_text_end:
                            wxid_text_end = tag_pos

                extracted_wxid = ocr_clean[wxid_text_start:wxid_text_end].strip()
                logger.info(f"提取到微信号: '{extracted_wxid}'")

        # 6.2 提取昵称
        nickname_start = ocr_clean.find("昵称")
        if nickname_start != -1:
            colon_pos = ocr_clean.find("：", nickname_start)
            if colon_pos == -1:
                colon_pos = ocr_clean.find(":", nickname_start)

            if colon_pos != -1:
                nickname_text_start = colon_pos + 1
                nickname_text_end = len(ocr_clean)

                for tag in tag_list:
                    if tag != "昵称":
                        tag_pos = ocr_clean.find(tag, nickname_text_start)
                        if tag_pos != -1 and tag_pos < nickname_text_end:
                            nickname_text_end = tag_pos

                extracted_nickname = ocr_clean[nickname_text_start:nickname_text_end].strip()
                logger.info(f"提取到昵称: '{extracted_nickname}'")

        # 6.3 提取备注
        remark_start = ocr_clean.find("备注")
        if remark_start != -1:
            colon_pos = ocr_clean.find("：", remark_start)
            if colon_pos == -1:
                colon_pos = ocr_clean.find(":", remark_start)

            if colon_pos != -1:
                remark_text_start = colon_pos + 1
            else:
                remark_text_start = remark_start + 2

            remark_text_end = len(ocr_clean)

            for tag in tag_list:
                if tag != "备注":
                    tag_pos = ocr_clean.find(tag, remark_text_start)
                    if tag_pos != -1 and tag_pos < remark_text_end:
                        remark_text_end = tag_pos

            extracted_remark = ocr_clean[remark_text_start:remark_text_end].strip()
            logger.info(f"提取到备注: '{extracted_remark}'")

        # 7. 清理提取结果
        # 清理昵称（可能包含多余标签）
        if extracted_nickname:
            for tag in tag_list:
                if tag in extracted_nickname:
                    tag_pos = extracted_nickname.find(tag)
                    if tag_pos != -1:
                        extracted_nickname = extracted_nickname[:tag_pos].strip()
                        break

        # 清理备注（可能包含多余标签）
        if extracted_remark:
            for tag in tag_list:
                if tag in extracted_remark:
                    tag_pos = extracted_remark.find(tag)
                    if tag_pos != -1:
                        extracted_remark = extracted_remark[:tag_pos].strip()
                        break

        # 清理微信号
        if extracted_wxid:
            extracted_wxid = extracted_wxid.strip()
            import re
            wxid_match = re.search(r'[a-zA-Z0-9_-]+', extracted_wxid)
            if wxid_match:
                extracted_wxid = wxid_match.group()

        # 8. 创建微信名列表（修复：即使为空也加入列表）
        wechat_name_list = []

        # 添加昵称（即使为空字符串）
        if extracted_nickname is not None:
            wechat_name_list.append(extracted_nickname)

        # 添加备注（即使为空字符串）
        if extracted_remark is not None:
            wechat_name_list.append(extracted_remark)

        # 去重（空字符串也会被去重）
        wechat_name_list = list(set(wechat_name_list))

        logger.info(f"微信名列表: {wechat_name_list}")
        logger.info(f"提取结果: 昵称='{extracted_nickname}', 备注='{extracted_remark}', 微信号='{extracted_wxid}'")

        # 9. 验证结果（只核验 wxid，不再核验昵称/备注）
        wxid_match = False
        if expected_wxid and extracted_wxid:
            expected_clean = expected_wxid.replace(' ', '').lower()
            extracted_clean = extracted_wxid.replace(' ', '').lower()
            if extracted_clean == expected_clean:
                wxid_match = True
                logger.info(f"微信号匹配: 期望='{expected_clean}', 实际='{extracted_clean}'")

        # 10. 设置返回结果
        result["extracted_info"]["nickname"] = extracted_nickname
        result["extracted_info"]["remark_name"] = extracted_remark
        result["extracted_info"]["wxid"] = extracted_wxid
        result["extracted_info"]["wechat_name_list"] = wechat_name_list
        # 不再核验昵称/备注，保持字段但固定为 False，避免影响旧调用方
        result["extracted_info"]["remark_match"] = False
        result["extracted_info"]["wxid_match"] = wxid_match
        result["extracted_info"]["nickname_match"] = False

        # 11. 判断整体是否成功（只核验 wxid）
        if not expected_wxid:
            result["success"] = False
            result["message"] = "未提供 expected_wxid，无法核验"
        elif wxid_match:
            result["success"] = True
            result["message"] = f"好友信息核对成功 (微信号: {extracted_wxid})"
        else:
            result["success"] = False
            result["message"] = f"微信号不匹配: 期望='{expected_wxid}'，实际='{extracted_wxid}'"

        logger.info(f"验证结果: {result['message']}")

        return result

    except Exception as e:
        result["message"] = f"核对好友信息失败: {str(e)}"
        logger.error(f"核对过程异常: {str(e)}")
        import traceback
        traceback.print_exc()
        return result


@keyword("点击用户信息弹窗更多选项")
def click_user_info_more_options(
        avatar_position: Dict[str, int] = None,
        max_retries: int = 5,
        verify_result: Dict[str, Any] = None
) -> Dict[str, Any]:
    """点击用户信息弹窗右上角的【…】按钮（修复版）

    根据气泡弹窗在左侧或右侧，计算【…】按钮位置并使用图标识别点击

    Args:
        avatar_position: 头像点击位置 {'x': int, 'y': int}
        max_retries: 最大重试次数
        verify_result: 核对好友信息的结果，包含气泡区域和位置信息

    Returns:
        Dict[str, Any]: 包含操作结果的字典
    """
    from robot.api import logger

    result = {
        "success": False,
        "message": "",
        "method_used": "",
        "bubble_side": "",
        "calculated_position": None,
        "icon_found": False,
        "click_position": None
    }

    try:
        logger.info("[点击用户信息弹窗更多选项] 开始执行")

        # 1. 检查必要参数
        if not verify_result or "extracted_info" not in verify_result:
            result["message"] = "缺少核对好友信息的结果"
            logger.error(result["message"])
            return result

        extracted_info = verify_result.get("extracted_info", {})
        bubble_side = extracted_info.get("bubble_side", "")
        bubble_region = extracted_info.get("bubble_region")

        if not bubble_side or not bubble_region:
            result["message"] = "核对结果中缺少气泡位置信息"
            logger.error(result["message"])
            return result

        logger.info(f"气泡位置: {bubble_side}")
        logger.info(f"气泡区域: {bubble_region}")

        result["bubble_side"] = bubble_side

        # 2. 准备【…】图标资源路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.normpath(
            os.path.join(script_dir, "../resources/images/more_options_icon")
        )

        # 检查目录是否存在
        if not os.path.exists(icon_path) or not os.path.isdir(icon_path):
            result["message"] = f"【…】图标资源目录不存在: {icon_path}"
            logger.error(result["message"])
            return result

        # 检查目录下是否有图片文件
        files = os.listdir(icon_path)
        image_files = [f for f in files if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp'))]
        
        if not image_files:
            result["message"] = f"【…】图标资源目录下没有找到图片文件: {icon_path}"
            logger.error(result["message"])
            return result

        logger.info(f"使用图标目录: {icon_path}，找到 {len(image_files)} 个图片文件")

        # 3. 计算【…】按钮位置（距上36px，距右36px）
        bubble_left, bubble_top, bubble_width, bubble_height = bubble_region

        # 【…】按钮在弹窗右上角，距上36px，距右36px
        target_x = bubble_left + bubble_width - 36
        target_y = bubble_top + 36

        # 确保坐标在合理范围内
        if target_x < bubble_left or target_y < bubble_top:
            result["message"] = f"计算的位置超出气泡区域: ({target_x}, {target_y})"
            logger.error(result["message"])
            return result

        logger.info(f"计算【…】按钮位置: ({target_x}, {target_y})")
        result["calculated_position"] = {"x": target_x, "y": target_y}

        # 4. 在计算位置附近进行图形识别
        # 定义搜索区域：以计算位置为中心，40x40像素的区域
        search_region = (
            target_x - 20,
            target_y - 20,
            40,
            40
        )

        # 使用较宽松的匹配配置
        conf_threshold = [0.8, 0.75, 0.7]
        tolerance = [0.25, 0.3, 0.35]

        found_location = None

        for attempt in range(max_retries):
            try:
                logger.info(f"尝试 {attempt + 1}/{max_retries}: 图形识别【…】按钮...")

                location = image_manager.find_image(
                    image_path=icon_path,
                    target_name=f"用户信息弹窗【…】按钮({bubble_side})",
                    region=search_region,
                    confidence_threshold=conf_threshold,
                    tolerance=tolerance
                )

                if location:
                    found_location = location
                    result["icon_found"] = True
                    logger.info(f"找到【…】按钮图标，位置: ({location['x']}, {location['y']})")
                    break
                else:
                    logger.info(f"第 {attempt + 1} 次未找到【…】按钮图标")

                if attempt < max_retries - 1:
                    time.sleep(0.3)

            except Exception as e:
                logger.warn(f"图形识别异常: {e}")
                if attempt < max_retries - 1:
                    time.sleep(0.3)

        # 5. 执行点击
        if found_location:
            # 点击识别到的图标位置
            click_x = found_location["x"]
            click_y = found_location["y"]

            logger.info(f"点击识别到的位置: ({click_x}, {click_y})")


            # 执行点击
            success = input_manager.click_at(
                x=click_x,
                y=click_y,
                target_name=f"用户信息弹窗【…】按钮(图标识别-{bubble_side})"
            )

            if success:
                result["success"] = True
                result["message"] = f"成功点击用户信息弹窗【…】按钮 (气泡位置: {bubble_side})"
                result["method_used"] = f"图形识别({bubble_side})"
                result["click_position"] = {"x": click_x, "y": click_y}

                # 等待下拉菜单展开
                time.sleep(1.0)
            else:
                result["message"] = "点击【…】按钮失败"
                result["method_used"] = f"图形识别({bubble_side})"
                result["click_position"] = {"x": click_x, "y": click_y}
        else:
            # 未识别到图标，使用计算位置点击
            logger.info("未识别到图标，使用计算位置点击")



            success = input_manager.click_at(
                x=target_x,
                y=target_y,
                target_name=f"用户信息弹窗【…】按钮(计算位置-{bubble_side})"
            )

            if success:
                result["success"] = True
                result["message"] = f"成功点击用户信息弹窗【…】按钮 (使用计算位置，气泡位置: {bubble_side})"
                result["method_used"] = f"计算位置({bubble_side})"
                result["click_position"] = {"x": target_x, "y": target_y}

                # 等待下拉菜单展开
                time.sleep(1.0)
            else:
                result["message"] = f"点击【…】按钮失败 (气泡位置: {bubble_side})"
                result["method_used"] = f"计算位置({bubble_side})"
                result["click_position"] = {"x": target_x, "y": target_y}

        return result

    except Exception as e:
        result["message"] = f"点击用户信息弹窗更多选项失败: {str(e)}"
        logger.error(f"点击用户信息弹窗更多选项失败: {e}")
        import traceback
        traceback.print_exc()
        return result


@keyword("点击删除联系人按钮")
def click_delete_contact_button(
        more_options_position: Dict[str, int] = None,
        max_retries: int = 3
) -> Dict[str, Any]:
    """在指定矩形区域内使用图形识别点击删除联系人按钮

    根据more_options_position坐标计算矩形区域，使用delete_contact_button.png进行图形识别

    Args:
        more_options_position: 【...】按钮点击位置 {'x': int, 'y': int}
        max_retries: 最大重试次数

    Returns:
        Dict[str, Any]: 包含操作结果的字典
    """
    from robot.api import logger

    result = {
        "success": False,
        "message": "",
        "method_used": "",
        "click_position": None,
        "icon_found": False,
        "search_region": None,
        "error": ""
    }

    try:
        logger.info("[点击删除联系人按钮] 开始执行")

        # 1. 检查必要参数
        if not more_options_position or 'x' not in more_options_position or 'y' not in more_options_position:
            result["message"] = "缺少【...】按钮位置参数"
            result["error"] = "缺少基准坐标"
            return result

        base_x = more_options_position['x']
        base_y = more_options_position['y']

        logger.info(f"基准坐标（【...】按钮点击位置）: ({base_x}, {base_y})")

        # 2. 计算矩形区域
        # 左上点: (1528, 249) 即为基准坐标
        # 宽度: 169, 高度: 218
        rect_left = base_x
        rect_top = base_y
        rect_width = 169
        rect_height = 218

        search_region = (
            rect_left,
            rect_top,
            rect_width,
            rect_height
        )

        logger.info(f"搜索区域: 左上({rect_left}, {rect_top}), 宽{rect_width}, 高{rect_height}")
        logger.info(f"右上点: ({rect_left + rect_width}, {rect_top})")
        logger.info(f"左下点: ({rect_left}, {rect_top + rect_height})")
        logger.info(f"右下点: ({rect_left + rect_width}, {rect_top + rect_height})")

        result["search_region"] = search_region

        # 3. 准备图形资源路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        icon_path = os.path.normpath(
            os.path.join(script_dir, "../resources/images/delete_contact_button/delete_contact_button.png")
        )

        # 检查图片文件是否存在
        if not os.path.exists(icon_path):
            result["message"] = f"图形资源文件不存在: {icon_path}"
            result["error"] = "图标文件不存在"
            return result

        logger.info(f"使用图标文件: {icon_path}")

        # 4. 配置识别参数
        icon_config = _get_icon_config("delete_contact_button")
        conf_threshold = icon_config.get("conf", [0.85, 0.8, 0.75])
        tolerance = icon_config.get("tol", [0.15, 0.2, 0.25])

        # 5. 在矩形区域内进行图形识别
        found_location = None

        for attempt in range(max_retries):
            try:
                logger.info(f"尝试 {attempt + 1}/{max_retries}: 在矩形区域内识别删除按钮...")

                location = image_manager.find_image(
                    image_path=icon_path,
                    target_name="删除联系人按钮",
                    region=search_region,
                    confidence_threshold=conf_threshold,
                    tolerance=tolerance
                )

                if location:
                    found_location = location
                    logger.info(f"找到删除按钮图标，位置: ({location['x']}, {location['y']})")
                    logger.info(f"图标区域: 左上角({location['left']}, {location['top']}), "
                                f"大小: {location['width']}x{location['height']}")
                    result["icon_found"] = True
                    break
                else:
                    logger.info(f"第 {attempt + 1} 次未找到删除按钮图标")

                if attempt < max_retries - 1:
                    time.sleep(0.5)

            except Exception as e:
                logger.error(f"图形识别异常: {e}")
                if attempt < max_retries - 1:
                    time.sleep(0.5)

        # 6. 执行点击或返回失败
        if found_location:
            # 点击识别到的图标位置
            click_x = found_location["x"]
            click_y = found_location["y"]

            logger.info(f"点击识别到的位置: ({click_x}, {click_y})")



            # 执行点击
            success = input_manager.click_at(
                x=click_x,
                y=click_y,
                target_name="删除联系人按钮(图形识别)"
            )

            if success:
                result["success"] = True
                result["message"] = "通过图形识别成功点击删除联系人按钮"
                result["method_used"] = "图形识别"
                result["click_position"] = {"x": click_x, "y": click_y}

                # 等待操作完成
                time.sleep(1.0)
            else:
                result["message"] = "点击识别到的删除按钮失败"
                result["method_used"] = "图形识别"
                result["click_position"] = {"x": click_x, "y": click_y}
                result["error"] = "点击失败"
        else:
            # 未识别到图形资源，返回失败
            result["message"] = "未识别到删除联系人按钮图形资源"
            result["method_used"] = "图形识别"
            result["error"] = "图标未识别到"
            logger.warn(f"在指定矩形区域内未识别到删除按钮图形资源")

        return result

    except Exception as e:
        result["message"] = f"点击删除联系人按钮失败: {str(e)}"
        result["error"] = str(e)
        logger.error(f"点击删除联系人按钮失败: {e}")
        import traceback
        traceback.print_exc()
        return result


@keyword("点击确认删除按钮")
def click_confirm_delete_button(max_retries: int = 3, more_options_position: Dict[str, int] = None) -> Dict[str, Any]:
    """点击确认删除按钮（优化版）- 基于坐标区域进行图标和OCR识别

    Args:
        max_retries: 最大重试次数
        more_options_position: 【...】按钮点击位置 {'x': int, 'y': int}

    Returns:
        Dict[str, Any]: 包含操作结果的字典
    """
    print("[点击确认删除按钮] 开始执行")

    result = {
        "success": False,
        "message": "",
        "method_used": "",
        "click_position": None,
        "icon_found": False,
        "ocr_text": "",
        "ocr_region": None
    }

    try:
        # 1. 检查必要参数
        if not more_options_position or 'x' not in more_options_position or 'y' not in more_options_position:
            result["message"] = "缺少【...】按钮位置参数"
            return result

        base_x = more_options_position['x']
        base_y = more_options_position['y']
        print(f"基准坐标（【...】点击位置）: ({base_x}, {base_y})")

        # 2. 计算两个关键点
        # 点A: X向左246，Y向下53
        point_a_x = base_x - 246
        point_a_y = base_y + 53

        # 点B: X向右37，Y向下319
        point_b_x = base_x + 37
        point_b_y = base_y + 319

        # 3. 确定矩形区域（以点A为左上角，点B为右下角）
        # 确保左上角坐标小于右下角坐标
        rect_left = min(point_a_x, point_b_x)
        rect_top = min(point_a_y, point_b_y)
        rect_right = max(point_a_x, point_b_x)
        rect_bottom = max(point_a_y, point_b_y)

        rect_width = rect_right - rect_left
        rect_height = rect_bottom - rect_top

        target_region = (
            rect_left,
            rect_top,
            rect_width,
            rect_height
        )

        print(f"点A: ({point_a_x}, {point_a_y})")
        print(f"点B: ({point_b_x}, {point_b_y})")
        print(f"目标识别区域: 左上角({target_region[0]}, {target_region[1]}), "
              f"大小{target_region[2]}x{target_region[3]}")

        result["ocr_region"] = target_region

        # 4. 准备图标资源路径
        script_dir = os.path.dirname(os.path.abspath(__file__))
        confirm_icon_path = os.path.normpath(
            os.path.join(script_dir, "../resources/images/confirm_delete_button/confirm_delete_button")
        )

        # 检查图片文件是否存在
        image_path = None
        if os.path.exists(confirm_icon_path + ".png"):
            image_path = confirm_icon_path + ".png"
        elif os.path.exists(confirm_icon_path + ".jpg"):
            image_path = confirm_icon_path + ".jpg"

        if not image_path:
            print("警告: 确认按钮图标文件不存在，将使用OCR识别")
            result["icon_found"] = False
        else:
            print(f"使用图标文件: {image_path}")

        # 5. 优先使用图标识别
        if image_path:
            print("方法1: 优先尝试图标识别")

            # 图标识别配置
            icon_config = _get_icon_config("confirm_delete_button")
            conf_threshold = icon_config.get("conf", [0.85, 0.8, 0.75])
            tolerance = icon_config.get("tol", [0.15, 0.2, 0.25])

            # 尝试多次识别
            for attempt in range(max_retries):
                try:
                    location = image_manager.find_image(
                        image_path=image_path,
                        target_name="确认删除按钮图标",
                        region=target_region,
                        confidence_threshold=conf_threshold,
                        tolerance=tolerance
                    )

                    if location:
                        print(f"✓ 找到确认删除按钮图标，位置: ({location['x']}, {location['y']})")
                        print(f"  图标区域: 左上角({location['left']}, {location['top']}), "
                              f"大小: {location['width']}x{location['height']}")



                        # 点击图标
                        success = input_manager.click_at(
                            x=location["x"],
                            y=location["y"],
                            target_name="确认删除按钮(图标识别)"
                        )

                        if success:
                            result["success"] = True
                            result["message"] = "通过图标识别成功点击确认删除按钮"
                            result["method_used"] = "图标识别"
                            result["click_position"] = {"x": location["x"], "y": location["y"]}
                            result["icon_found"] = True

                            # 等待操作完成
                            time.sleep(1.0)
                            return result
                        else:
                            print(f"  点击图标失败")
                    else:
                        print(f"  未找到确认删除按钮图标 (尝试{attempt + 1}/{max_retries})")

                except Exception as e:
                    print(f"  图标识别异常: {e}")

                if attempt < max_retries - 1:
                    time.sleep(0.5)

            print("图标识别未找到目标，尝试OCR识别")
        else:
            print("无图标文件，跳过图标识别")

        # 6. 备用方法：OCR识别
        print("方法2: 使用OCR识别文字")

        desktop = image_manager._get_desktop_instance()
        if desktop is None:
            result["message"] = "无法获取桌面实例"
            return result

        # 尝试多次OCR识别
        for attempt in range(max_retries):
            try:
                screenshot = desktop.take_screenshot()
                ocr_text = image_manager.perform_ocr(
                    image_input=screenshot,
                    region=target_region,
                    scale_factor=2.5,
                    use_blur=True
                )

                if ocr_text:
                    result["ocr_text"] = ocr_text
                    print(f"OCR识别结果:\n{ocr_text}")

                    # 查找确认/删除相关按钮
                    # 确认弹窗通常有两个按钮：取消和确认，我们需要找到确认/删除按钮
                    lines = []
                    if '\n' in ocr_text:
                        lines = [line.strip() for line in ocr_text.split('\n') if line.strip()]
                    else:
                        import re
                        potential_lines = re.split(r'[。；;、，,]', ocr_text)
                        lines = [line.strip() for line in potential_lines if line.strip()]

                    print(f"解析到 {len(lines)} 行文本")

                    # 查找确认/删除按钮（通常在最右侧）
                    # 按钮关键词：确认、确定、删除、是、Delete、Confirm、OK
                    confirm_keywords = ["确认", "确定", "删除", "是", "delete", "confirm", "ok", "yes"]
                    target_button_index = -1
                    target_button_text = ""

                    for i, line in enumerate(lines):
                        line_lower = line.lower()
                        for keyword in confirm_keywords:
                            if keyword.lower() in line_lower:
                                target_button_index = i
                                target_button_text = line
                                print(f"找到确认按钮文本 {i + 1}: '{line}'")
                                break
                        if target_button_index >= 0:
                            break

                    if target_button_index >= 0:
                        # 计算点击位置
                        # 确认按钮通常在弹窗右侧，我们可以根据文本位置计算

                        # 策略1: 假设按钮在弹窗右侧区域
                        button_x = rect_left + int(rect_width * 0.7)  # 右侧30%区域

                        # 策略2: 根据行号计算Y坐标
                        line_height = 40  # 每行高度
                        button_y = rect_top + (target_button_index * line_height) + int(line_height * 0.5)

                        # 调整位置，确保在区域内
                        button_x = max(rect_left + 10, min(button_x, rect_left + rect_width - 10))
                        button_y = max(rect_top + 10, min(button_y, rect_top + rect_height - 10))

                        print(f"计算点击位置: ({button_x}, {button_y})")



                        # 点击
                        success = input_manager.click_at(
                            x=button_x,
                            y=button_y,
                            target_name="确认删除按钮(OCR识别)"
                        )

                        if success:
                            result["success"] = True
                            result["message"] = f"通过OCR识别成功点击确认删除按钮 (按钮文本: '{target_button_text}')"
                            result["method_used"] = "OCR识别"
                            result["click_position"] = {"x": button_x, "y": button_y}

                            time.sleep(0.3)
                            return result
                        else:
                            print(f"  点击OCR计算位置失败")
                    else:
                        print("OCR识别未找到确认按钮文本")
                        # 如果没有找到明确按钮，尝试点击区域中心偏右位置
                        print("尝试点击区域中心偏右位置")

                        center_x = rect_left + int(rect_width * 0.7)
                        center_y = rect_top + int(rect_height * 0.5)

                        success = input_manager.click_at(
                            x=center_x,
                            y=center_y,
                            target_name="确认删除按钮(区域中心)"
                        )

                        if success:
                            result["success"] = True
                            result["message"] = "通过区域中心成功点击确认删除按钮"
                            result["method_used"] = "区域中心"
                            result["click_position"] = {"x": center_x, "y": center_y}

                            time.sleep(0.3)
                            return result

                    break  # 退出重试循环
                else:
                    print(f"OCR未识别到文本 (尝试{attempt + 1}/{max_retries})")

            except Exception as e:
                print(f"OCR识别异常: {e}")

            if attempt < max_retries - 1:
                time.sleep(0.5)

        # 7. 最终备用方案：基于基准坐标的多个固定偏移点击
        print("方法3: 尝试多个固定偏移位置")

        # 确认弹窗通常在基准坐标的左下区域
        offset_positions = [
            {"name": "左下1", "x_offset": -150, "y_offset": 200},
            {"name": "左下2", "x_offset": -180, "y_offset": 180},
            {"name": "左下3", "x_offset": -120, "y_offset": 220},
            {"name": "左下4", "x_offset": -200, "y_offset": 250},
            {"name": "中心", "x_offset": -100, "y_offset": 150},
        ]

        for pos in offset_positions:
            click_x = base_x + pos["x_offset"]
            click_y = base_y + pos["y_offset"]

            print(f"尝试固定偏移 {pos['name']}: ({click_x}, {click_y})")


            success = input_manager.click_at(
                x=click_x,
                y=click_y,
                target_name=f"确认删除按钮(固定偏移{pos['name']})"
            )

            if success:
                result["success"] = True
                result["message"] = f"通过固定偏移成功点击确认删除按钮 ({pos['name']})"
                result["method_used"] = f"固定偏移({pos['name']})"
                result["click_position"] = {"x": click_x, "y": click_y}

                time.sleep(0.3)
                return result

        result["message"] = "所有方法都失败，无法点击确认删除按钮"
        print("所有方法都失败")

    except Exception as e:
        result["message"] = f"点击确认删除按钮失败: {str(e)}"
        print(f"点击确认删除按钮失败: {e}")
        import traceback
        traceback.print_exc()

    return result