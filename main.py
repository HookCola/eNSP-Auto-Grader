"""
eNSP 拓扑自动评分工具 v3.2 (文件夹完整配置版)
- 标准答案：选择文件夹（包含 .topo + 设备配置）
- 自动从 vrpcfg.zip 提取完整配置
- AI 同时读取拓扑 + 配置，评分更准确
"""

import sys
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile
import tempfile
from datetime import datetime
from typing import List, Dict, Optional, Tuple
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTextEdit, QPushButton, QLabel, QLineEdit, QProgressBar,
    QMessageBox, QFileDialog, QFormLayout, QSpinBox,
    QListWidget, QListWidgetItem, QDialog, QGraphicsOpacityEffect, QDialogButtonBox, QComboBox
)
from PySide6.QtCore import Qt, QThread, Signal as pyqtSignal, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QAction, QColor

from core.grader import AIGrader


THEMES = {
    "light": {
        "window_bg_start": "#f8fafc",
        "window_bg_end": "#eef2f7",
        "card_bg": "#ffffff",
        "card_bg_alt": "#f8fafc",
        "text_primary": "#0f172a",
        "text_secondary": "#475569",
        "text_muted": "#64748b",
        "border": "#dbe3ee",
        "border_focus": "#60a5fa",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "accent_pressed": "#1e40af",
        "success": "#16a34a",
        "warning": "#d97706",
        "danger": "#dc2626",
        "progress_bg": "#dbeafe",
        "log_bg": "#0f172a",
        "log_text": "#d1e3ff",
        "status_loading_bg": "#eff6ff",
        "status_ok_bg": "#ecfdf3",
        "status_error_bg": "#fff1f2",
        "status_info_bg": "#f1f5f9",
        "status_loading_fg": "#1d4ed8",
        "status_ok_fg": "#15803d",
        "status_error_fg": "#be123c",
        "status_info_fg": "#334155",
    },
    "dark": {
        "window_bg_start": "#0b1220",
        "window_bg_end": "#111827",
        "card_bg": "#131c2e",
        "card_bg_alt": "#0f172a",
        "text_primary": "#e2e8f0",
        "text_secondary": "#cbd5e1",
        "text_muted": "#94a3b8",
        "border": "#233148",
        "border_focus": "#60a5fa",
        "accent": "#3b82f6",
        "accent_hover": "#60a5fa",
        "accent_pressed": "#2563eb",
        "success": "#22c55e",
        "warning": "#f59e0b",
        "danger": "#f43f5e",
        "progress_bg": "#1e293b",
        "log_bg": "#020617",
        "log_text": "#bfdbfe",
        "status_loading_bg": "#1e3a8a",
        "status_ok_bg": "#14532d",
        "status_error_bg": "#881337",
        "status_info_bg": "#334155",
        "status_loading_fg": "#dbeafe",
        "status_ok_fg": "#dcfce7",
        "status_error_fg": "#ffe4e6",
        "status_info_fg": "#e2e8f0",
    }
}


def score_color(theme_tokens: Dict, total_score: int) -> str:
    if total_score >= 8:
        return theme_tokens["success"]
    if total_score >= 5:
        return theme_tokens["warning"]
    return theme_tokens["danger"]


def build_stylesheet(theme_tokens: Dict) -> str:
    return f"""
    QMainWindow, QDialog {{
        background-color: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 1,
            stop: 0 {theme_tokens['window_bg_start']},
            stop: 1 {theme_tokens['window_bg_end']}
        );
        color: {theme_tokens['text_primary']};
    }}

    #RootWidget {{
        background: transparent;
    }}

    QScrollArea {{
        background: transparent;
        border: 0;
    }}

    QWidget#qt_scrollarea_viewport {{
        background: transparent;
        border: 0;
    }}

    QWidget#PageWidget {{
        background: transparent;
    }}

    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}

    #CardPanel {{
        background: {theme_tokens['card_bg']};
        border: 1px solid {theme_tokens['border']};
        border-radius: 16px;
    }}

    #TopStatusBar {{
        background: {theme_tokens['card_bg']};
        border: 1px solid {theme_tokens['border']};
        border-radius: 12px;
        padding: 4px;
    }}

    #StatusBadge {{
        border-radius: 10px;
        padding: 6px 10px;
        font-weight: 600;
    }}

    #StatusBadge[state="loading"] {{
        background: {theme_tokens['status_loading_bg']};
        color: {theme_tokens['status_loading_fg']};
    }}

    #StatusBadge[state="ok"] {{
        background: {theme_tokens['status_ok_bg']};
        color: {theme_tokens['status_ok_fg']};
    }}

    #StatusBadge[state="error"] {{
        background: {theme_tokens['status_error_bg']};
        color: {theme_tokens['status_error_fg']};
    }}

    #StatusBadge[state="info"] {{
        background: {theme_tokens['status_info_bg']};
        color: {theme_tokens['status_info_fg']};
    }}

    QLabel {{
        color: {theme_tokens['text_primary']};
    }}

    QLabel[role="section-title"] {{
        color: {theme_tokens['text_secondary']};
        font-size: 13px;
        font-weight: 600;
        letter-spacing: 0.3px;
    }}

    QLabel[role="hint"] {{
        color: {theme_tokens['text_muted']};
    }}

    QPushButton {{
        background: {theme_tokens['card_bg_alt']};
        color: {theme_tokens['text_primary']};
        border: 1px solid {theme_tokens['border']};
        border-radius: 10px;
        padding: 8px 12px;
    }}

    QPushButton:hover {{
        border-color: {theme_tokens['border_focus']};
    }}

    QPushButton:pressed {{
        background: {theme_tokens['window_bg_end']};
    }}

    QPushButton:disabled {{
        color: {theme_tokens['text_muted']};
        border-color: {theme_tokens['border']};
    }}

    QPushButton[role="primary"] {{
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {theme_tokens['accent']},
            stop: 1 {theme_tokens['accent_hover']}
        );
        color: #ffffff;
        border: 0;
        font-weight: 700;
        min-height: 42px;
    }}

    QPushButton[role="primary"]:hover {{
        background: {theme_tokens['accent_hover']};
    }}

    QPushButton[role="primary"]:pressed {{
        background: {theme_tokens['accent_pressed']};
    }}

    QComboBox {{
        background: transparent;
        color: {theme_tokens['text_primary']};
        border: 1px solid {theme_tokens['border']};
        border-radius: 10px;
        padding: 6px 10px;
        min-height: 32px;
    }}

    QComboBox::drop-down {{
        border: 0;
        width: 24px;
        background: transparent;
    }}

    QComboBox:focus {{
        border: 1px solid {theme_tokens['border_focus']};
    }}

    QComboBox QAbstractItemView {{
        background: {theme_tokens['card_bg']};
        color: {theme_tokens['text_primary']};
        border: 1px solid {theme_tokens['border']};
        selection-background-color: {theme_tokens['accent']};
        selection-color: #ffffff;
        outline: 0;
        padding: 4px;
    }}

    QLineEdit, QTextEdit, QListWidget {{
        background: {theme_tokens['card_bg_alt']};
        color: {theme_tokens['text_primary']};
        border: 1px solid {theme_tokens['border']};
        border-radius: 10px;
        padding: 8px;
        selection-background-color: {theme_tokens['accent']};
    }}

    QLineEdit:focus, QTextEdit:focus, QListWidget:focus {{
        border: 1px solid {theme_tokens['border_focus']};
    }}

    QTextEdit#LogText {{
        background: {theme_tokens['log_bg']};
        color: {theme_tokens['log_text']};
        font-family: "Consolas", "Courier New", monospace;
    }}

    QProgressBar {{
        border: 1px solid {theme_tokens['border']};
        border-radius: 8px;
        background: {theme_tokens['progress_bg']};
        min-height: 18px;
        text-align: center;
        color: {theme_tokens['text_primary']};
    }}

    QProgressBar::chunk {{
        border-radius: 8px;
        background: qlineargradient(
            x1: 0, y1: 0, x2: 1, y2: 0,
            stop: 0 {theme_tokens['accent']},
            stop: 1 {theme_tokens['accent_hover']}
        );
    }}

    QMenuBar {{
        background: {theme_tokens['card_bg']};
        color: {theme_tokens['text_primary']};
        border-bottom: 1px solid {theme_tokens['border']};
    }}

    QMenuBar::item:selected {{
        background: {theme_tokens['card_bg_alt']};
        border-radius: 6px;
    }}

    QMenu {{
        background: {theme_tokens['card_bg']};
        color: {theme_tokens['text_primary']};
        border: 1px solid {theme_tokens['border']};
    }}

    QMenu::item:selected {{
        background: {theme_tokens['card_bg_alt']};
    }}
    """


# ==================== 日志记录类 ====================
class Logger:
    def __init__(self, callback=None):
        self.callback = callback

    def log(self, message: str, level: str = "INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_msg = f"[{timestamp}] [{level}] {message}"

        if self.callback:
            self.callback(log_msg)
        print(log_msg)

    def info(self, message: str):
        self.log(message, "INFO")

    def warning(self, message: str):
        self.log(message, "WARNING")

    def error(self, message: str):
        self.log(message, "ERROR")

    def success(self, message: str):
        self.log(message, "SUCCESS")

    def debug(self, message: str):
        self.log(message, "DEBUG")


# ==================== eNSP XML 解析器 ====================
class TopoXMLParser:
    @staticmethod
    def parse(filepath: str, logger: Logger = None) -> Dict:
        result = {
            "filename": os.path.basename(filepath),
            "devices": [],
            "connections": []
        }

        try:
            # 尝试多种编码
            encodings = ['utf-8', 'gbk', 'gb18030', 'utf-16']
            content = None
            for enc in encodings:
                try:
                    with open(filepath, 'r', encoding=enc) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue

            if not content:
                raise Exception("无法解码文件")

            root = ET.fromstring(content)

            devices_node = root.find('devices')
            if devices_node is not None:
                for dev_node in devices_node.findall('dev'):
                    device = {
                        "id": dev_node.get('id', ''),
                        "name": dev_node.get('name', ''),
                        "model": dev_node.get('model', ''),
                        "com_port": dev_node.get('com_port', ''),
                        "interfaces": {},
                        "tips": []
                    }

                    slot_node = dev_node.find(".//slot[@isMainBoard='1']")
                    if slot_node is not None:
                        for iface_node in slot_node.findall("interface"):
                            sztype = iface_node.get('sztype', '')
                            ifacename = iface_node.get('interfacename', '')
                            count = int(iface_node.get('count', 0))

                            if ifacename:
                                device["interfaces"][ifacename] = {
                                    "type": sztype,
                                    "count": count
                                }

                    result["devices"].append(device)

            lines_node = root.find('lines')
            if lines_node is not None:
                for line_node in lines_node.findall('line'):
                    result["connections"].append({
                        "src_id": line_node.get('srcDeviceID', ''),
                        "dest_id": line_node.get('dest_deviceID', '')
                    })

            txttips_node = root.find('txttips')
            if txttips_node is not None:
                tips_by_device = {}
                for tip_node in txttips_node.findall('txttip'):
                    content_tip = tip_node.get('content', '')
                    if content_tip:
                        for device in result["devices"]:
                            if device["name"] in content_tip:
                                if device["name"] not in tips_by_device:
                                    tips_by_device[device["name"]] = []
                                tips_by_device[device["name"]].append(content_tip)

                for device in result["devices"]:
                    device["tips"] = tips_by_device.get(device["name"], [])

            # 建立 ID -> 名称 映射
            result["id_to_name"] = {dev["id"]: dev["name"] for dev in result["devices"]}

            if logger:
                logger.success(f"解析 {result['filename']}: {len(result['devices'])} 个设备")

        except Exception as e:
            result["error"] = str(e)
            if logger:
                logger.error(f"解析失败: {str(e)}")

        return result

    @staticmethod
    def to_summary_text(topo_json: Dict) -> str:
        summary = f"拓扑文件: {topo_json.get('filename', 'unknown')}\n"

        for device in topo_json.get("devices", []):
            summary += f"\n设备: {device['name']} ({device.get('model', 'unknown')})\n"
            summary += f"  ID: {device['id']}\n"

            if device.get("interfaces"):
                summary += "  接口:\n"
                for ifacename, ifinfo in device["interfaces"].items():
                    summary += f"    - {ifacename}: {ifinfo['type']} x{ifinfo['count']}\n"

            if device.get("tips"):
                summary += "  配置提示:\n"
                for tip in device["tips"]:
                    summary += f"    • {tip}\n"

        if topo_json.get("connections"):
            summary += f"\n连接关系: {len(topo_json['connections'])} 条\n"

        return summary


# ==================== 配置文件提取器 ====================
class ConfigExtractor:
    @staticmethod
    def extract_folder(folder_path: str, logger: Logger = None) -> Dict:
        """从文件夹提取所有设备的完整配置"""
        result = {
            "folder_path": folder_path,
            "topo_file": None,
            "topo_data": None,
            "configs": {}  # 设备名 -> 配置内容
        }

        if not os.path.isdir(folder_path):
            if logger:
                logger.error("路径不是文件夹")
            result["error"] = "不是文件夹"
            return result

        # 1. 查找 .topo 文件
        topo_file = None
        for file in os.listdir(folder_path):
            if file.endswith('.topo'):
                topo_file = os.path.join(folder_path, file)
                break

        if not topo_file:
            if logger:
                logger.error("未找到 .topo 文件")
            result["error"] = "缺少 .topo 文件"
            return result

        result["topo_file"] = topo_file
        topo_data = TopoXMLParser.parse(topo_file, logger)
        result["topo_data"] = topo_data

        if "error" in topo_data:
            result["error"] = topo_data["error"]
            return result

        # 2. 提取各设备配置
        id_to_name = topo_data.get("id_to_name", {})

        for item in os.listdir(folder_path):
            item_path = os.path.join(folder_path, item)
            if not os.path.isdir(item_path):
                continue

            device_id = os.path.basename(item_path)

            # 查找 vrpcfg.zip
            zip_path = os.path.join(item_path, "vrpcfg.zip")
            if not os.path.exists(zip_path):
                continue

            try:
                # 解压并读取 vrpcfg.cfg
                config_content = ConfigExtractor._extract_config(zip_path)

                # 获取设备名称
                device_name = id_to_name.get(device_id, device_id)
                result["configs"][device_name] = {
                    "device_id": device_id,
                    "config": config_content
                }

                if logger:
                    logger.success(f"提取配置: {device_name} ({len(config_content)} 字符)")

            except Exception as e:
                if logger:
                    logger.error(f"提取配置失败 {device_id}: {str(e)}")

        if logger:
            logger.success(f"共提取 {len(result['configs'])} 个设备配置")

        return result

    @staticmethod
    def _extract_config(zip_path: str) -> str:
        """解压 zip 并读取 vrpcfg.cfg"""
        temp_dir = tempfile.mkdtemp(prefix="ensp_extract_")

        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                zf.extract("vrpcfg.cfg", temp_dir)

            cfg_path = os.path.join(temp_dir, "vrpcfg.cfg")
            with open(cfg_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            return content
        finally:
            cfg_path = os.path.join(temp_dir, "vrpcfg.cfg")
            if os.path.exists(cfg_path):
                os.remove(cfg_path)
            try:
                os.rmdir(temp_dir)
            except OSError:
                pass


# ==================== JSON 格式 ====================
GRADING_RESULT_JSON_SCHEMA = """评分结果 JSON 格式说明：
{
  "total_score": 12,
  "details": [
    {
      "rubric_item": "评分项A（名称需与rubric一致）",
      "score": 4,
      "max_score": 5,
      "reason": "给分依据"
    },
    {
      "rubric_item": "评分项B（名称需与rubric一致）",
      "score": 8,
      "max_score": 10,
      "reason": "给分依据"
    }
  ],
  "summary": "总体评价"
}

重要规则:
- total_score 必须等于 details 中所有 score 之和
- rubric_item 必须完全匹配评分依据中的 name（一字不差）
- details 数组长度必须等于 rubric 数组长度
- 不可以自行创造额外评分项，也不能遗漏 rubric 项
- 每个 detail 的 max_score 必须等于对应 rubric 项的 points"""


# ==================== AI 服务启动线程 ====================
class AIStarterThread(QThread):
    ready = pyqtSignal(bool)

    def __init__(self, grader: AIGrader, logger: Logger = None):
        super().__init__()
        self.grader = grader
        self.logger = logger

    def run(self):
        if self.logger:
            self.logger.info("启动 AI 服务...")

        success = self.grader.start_server()

        if self.logger:
            if success:
                self.logger.success("AI 服务启动成功")
            else:
                self.logger.error("AI 服务启动失败")

        self.ready.emit(success)


# ==================== AI 生成评分依据线程 ====================
class GenerateRubricThread(QThread):
    finished = pyqtSignal(dict)

    def __init__(
        self,
        grader: AIGrader,
        standard_folder: Dict,
        total_score: int,
        logger: Logger = None,
        requirement_prompt: str = "",
        timeout_seconds: int = 120,
    ):
        super().__init__()
        self.grader = grader
        self.standard_folder = standard_folder
        self.total_score = total_score
        self.logger = logger
        self.requirement_prompt = requirement_prompt
        self.timeout_seconds = timeout_seconds

    def run(self):
        if self.logger:
            self.logger.info(f"生成评分依据 JSON: 总分 {self.total_score}")

        # 构建标准答案文本
        standard_text = self._build_standard_answer_text()

        try:
            if self.logger:
                self.logger.info("发送 AI 请求...")

            prompt = standard_text + f"""

评分需求与提示词（可选）：
{self.requirement_prompt if self.requirement_prompt else "（无）"}

根据以上标准答案（包含拓扑和完整配置），生成评分依据 JSON。

总分: {self.total_score} 分

要求:
1. 结合拓扑结构（设备连接）和配置内容（OSPF、接口 IP 等）
2. 合理分配分值到多个评分项 - **必须保证所有rubric项的points之和严格等于总分！**
3. 每个评分项要有明确的评分标准
4. 严格按照以下 JSON 格式输出

评分依据 JSON 格式:
{{
  "total_score": {self.total_score},
  "rubric": [
    {{
      "name": "评分项名称",
      "points": 分值,
      "criteria": ["评分标准1", "评分标准2"]
    }}
  ]
}}
"""

            rubric_json = self.grader.generate_json(
                prompt,
                timeout=self.timeout_seconds,
                temperature=0,
                top_p=0.9,
            )

            if self.logger:
                self.logger.success(f"生成了 {len(rubric_json.get('rubric', []))} 个评分项")

            self.finished.emit(rubric_json)

        except Exception as e:
            error_msg = f"生成失败: {str(e)}"
            if self.logger:
                self.logger.error(error_msg)
            self.finished.emit({"error": error_msg})

    def _build_standard_answer_text(self) -> str:
        text = "标准答案（标准配置，学生必须严格匹配）:\n\n"

        # 拓扑信息
        topo = self.standard_folder["topo_data"]
        text += TopoXMLParser.to_summary_text(topo)

        # 配置信息
        text += "\n" + "="*80 + "\n"
        text += "完整设备配置（这是正确答案）:\n"
        text += "="*80 + "\n"

        for device_name, cfg_info in self.standard_folder["configs"].items():
            config = cfg_info["config"]
            text += f"\n【{device_name}】\n"
            text += config + "\n"

        return text


# ==================== 评分线程 ====================
class GradingThread(QThread):
    progress_update = pyqtSignal(int, int)
    result_ready = pyqtSignal(dict)
    finished = pyqtSignal()

    def __init__(self, grader: AIGrader, rubric_json: Dict,
                 standard_folder: Dict, student_folders: List[Dict],
                 logger: Logger = None, timeout_seconds: int = 120):
        super().__init__()
        self.grader = grader
        self.rubric_json = rubric_json
        self.standard_folder = standard_folder
        self.student_folders = student_folders
        self.logger = logger
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _safe_int(value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _normalize_grading_result(self, grading_result: Dict) -> Tuple[Dict, bool, str]:
        rubric_items = self.rubric_json.get("rubric", []) if isinstance(self.rubric_json, dict) else []
        rubric_points_map = {
            item.get("name", "").strip(): self._safe_int(item.get("points", 0), 0)
            for item in rubric_items
            if isinstance(item, dict) and item.get("name", "").strip()
        }
        rubric_order = list(rubric_points_map.keys())

        raw_details = grading_result.get("details", []) if isinstance(grading_result, dict) else []
        if not isinstance(raw_details, list):
            raw_details = []

        raw_detail_map: Dict[str, Dict] = {}
        dropped_items = 0

        for raw_item in raw_details:
            if not isinstance(raw_item, dict):
                dropped_items += 1
                continue

            rubric_item = str(raw_item.get("rubric_item", "")).strip()
            if rubric_item not in rubric_points_map:
                dropped_items += 1
                continue

            if rubric_item in raw_detail_map:
                dropped_items += 1
                continue

            raw_detail_map[rubric_item] = raw_item

        normalized_details = []
        changed = False

        for rubric_name in rubric_order:
            max_score = rubric_points_map[rubric_name]
            raw_item = raw_detail_map.get(rubric_name, {})

            raw_score = self._safe_int(raw_item.get("score", 0), 0)
            clamped_score = max(0, min(raw_score, max_score))
            reason = str(raw_item.get("reason", "")).strip()

            if not reason:
                reason = "未提供给分依据"

            normalized_item = {
                "rubric_item": rubric_name,
                "score": clamped_score,
                "max_score": max_score,
                "reason": reason,
            }
            normalized_details.append(normalized_item)

            if raw_item:
                if (
                    raw_item.get("rubric_item") != rubric_name
                    or self._safe_int(raw_item.get("score", 0), 0) != clamped_score
                    or self._safe_int(raw_item.get("max_score", max_score), max_score) != max_score
                    or str(raw_item.get("reason", "")).strip() != reason
                ):
                    changed = True
            else:
                changed = True

        if dropped_items > 0:
            changed = True

        recalculated_total = sum(item["score"] for item in normalized_details)
        original_total = self._safe_int(grading_result.get("total_score", 0), 0) if isinstance(grading_result, dict) else 0
        if original_total != recalculated_total:
            changed = True

        summary = ""
        if isinstance(grading_result, dict):
            summary = str(grading_result.get("summary", "")).strip()

        normalized_result = {
            "total_score": recalculated_total,
            "details": normalized_details,
            "summary": summary,
        }

        reason = (
            f"dropped={dropped_items}, missing={len(rubric_order) - len(raw_detail_map)}, "
            f"total={original_total}->{recalculated_total}"
        )

        return normalized_result, changed, reason

    def run(self):
        results = {}

        standard_text = self._build_standard_answer_text()

        if self.logger:
            self.logger.debug(f"[DEBUG] 标准答案长度: {len(standard_text)} 字符")
            self.logger.debug(f"[DEBUG] 标准答案预览: {standard_text[:500]}...")

        for i, student_folder in enumerate(self.student_folders):
            folder_name = os.path.basename(student_folder["folder_path"])
            self.progress_update.emit(i + 1, len(self.student_folders))

            if self.logger:
                self.logger.info(f"评分: {folder_name} ({i+1}/{len(self.student_folders)})")

            try:
                prompt = self._build_prompt(standard_text, student_folder)

                if self.logger:
                    self.logger.debug(f"[DEBUG] Prompt 长度: {len(prompt)} 字符")
                    self.logger.debug(f"[DEBUG] Prompt 预览:\n{prompt[:1000]}")

                grading_result = self.grader.generate_json(
                    prompt,
                    timeout=self.timeout_seconds,
                    temperature=0,
                    top_p=0.9,
                )

                normalized_result, changed, normalize_reason = self._normalize_grading_result(grading_result)
                total_score = normalized_result["total_score"]
                details = normalized_result["details"]
                summary = normalized_result["summary"]

                if self.logger:
                    if changed:
                        self.logger.warning(f"{folder_name}: 评分结果已归一化 ({normalize_reason})")
                    self.logger.success(f"{folder_name}: {total_score}分")
                    self.logger.debug(f"[DEBUG] 原始评分详情: {json.dumps(grading_result, ensure_ascii=False)}")
                    self.logger.debug(f"[DEBUG] 归一化评分详情: {json.dumps(normalized_result, ensure_ascii=False)}")
                    self.logger.debug(f"[DEBUG] 理由预览: {summary}")

                results[folder_name] = normalized_result

            except Exception as e:
                error_msg = f"评分失败: {str(e)}"
                if self.logger:
                    self.logger.error(f"{folder_name}: {error_msg}")
                results[folder_name] = {
                    "total_score": 0,
                    "details": [],
                    "summary": error_msg
                }

        self.result_ready.emit(results)
        self.finished.emit()

    def _build_answer_text(self, folder_data: Dict) -> str:
        folder_name = os.path.basename(folder_data["folder_path"])
        text = f"学生答案（{folder_name}，包含拓扑和完整配置）:\n\n"

        if hasattr(self, 'logger') and self.logger:
            self.logger.debug(f"[DEBUG] 学生答案文件夹: {folder_name}")
            self.logger.debug(f"[DEBUG] 配置数量: {len(folder_data.get('configs', {}))}")

        # 拓扑
        topo = folder_data["topo_data"]
        text += TopoXMLParser.to_summary_text(topo)

        # 配置
        text += "\n" + "="*80 + "\n"
        text += "完整设备配置:\n"
        text += "="*80 + "\n"

        for device_name, cfg_info in folder_data["configs"].items():
            config = cfg_info["config"]
            text += f"\n【{device_name}】\n"
            text += config + "\n"

        return text

    def _build_standard_answer_text(self) -> str:
        return self._build_answer_text(self.standard_folder)

    def _build_prompt(self, standard_text: str, student_folder: Dict) -> str:
        student_text = self._build_answer_text(student_folder)

        rubric_text = json.dumps(self.rubric_json, ensure_ascii=False, indent=2)

        prompt = f"""你是专业的网络实验评分助理。请严格根据评分依据，对比【标准答案】和【学生答案】。

=========================================
【评分依据】
=========================================
{rubric_text}

=========================================
【标准答案】（正确答案，学生必须严格匹配）
=========================================
{standard_text}

=========================================
【学生答案】（学生提交的答案，可能与标准答案不同）
=========================================
{student_text}

=========================================
【评分要求】
=========================================
1. 严格对比【标准答案】和【学生答案】，找出所有差异
2. 按照评分依据逐项评分（严格遵守）：
   - 必须为rubric中的每个评分项生成一个detail项
   - detail的rubric_item字段必须完全匹配rubric中对应的name字段
   - 完全匹配：给满分
   - 部分匹配：给部分分
   - 完全不符：不给分
3. 特别注意：
   - details数组的长度必须等于rubric数组的长度
   - 每个rubric对应一个detail，不能少也不能多
   - 不要自行创造额外的评分项
   - 不要拆分或合并评分依据中的评分项
4. 每个评分项都要说明：为什么给这个分？哪里对？哪里错？
5. 输出格式：JSON

=========================================
【输出格式】
=========================================
{GRADING_RESULT_JSON_SCHEMA}
"""

        return prompt


# ==================== 详情查看对话框 ====================
class DetailDialog(QDialog):
    def __init__(self, folder_name: str, result: Dict, theme_tokens: Dict, parent=None):
        super().__init__(parent)
        self.theme_tokens = theme_tokens
        self.setWindowTitle(f"评分详情 - {folder_name}")
        self.resize(700, 600)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        header_layout = QHBoxLayout()
        title_label = QLabel(f"<b>{folder_name}</b>")
        title_label.setProperty("role", "section-title")

        total_score = result.get("total_score", 0)
        total_score_color = score_color(self.theme_tokens, total_score)
        score_label = QLabel(f"<b>总分: {total_score} 分</b>")
        score_label.setStyleSheet(f"font-size: 20px; color: {total_score_color};")

        header_layout.addWidget(title_label)
        header_layout.addWidget(score_label)
        header_layout.addStretch()
        layout.addLayout(header_layout)

        section_label = QLabel("详细评分")
        section_label.setProperty("role", "section-title")
        layout.addWidget(section_label)

        details_text = QTextEdit()
        details_text.setReadOnly(True)

        details = result.get("details", [])
        for item in details:
            name = item.get("rubric_item", "")
            score = item.get("score", 0)
            max_score = item.get("max_score", 0)
            reason = item.get("reason", "")

            details_text.append(f"<b>{name}</b>: {score}/{max_score} 分")
            if reason:
                details_text.append(f"  理由: {reason}")
            details_text.append("")

        summary = result.get("summary", "")
        if summary:
            details_text.append(f"<b>总结:</b> {summary}")

        layout.addWidget(details_text)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        close_btn = QPushButton("关闭")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)
        layout.addLayout(btn_layout)


class SettingsDialog(QDialog):
    def __init__(self, llm_url: str, model_name: str, timeout_seconds: int, llama_server_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.resize(520, 260)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(10)

        self.llm_url_input = QLineEdit(llm_url)
        self.llm_url_input.setPlaceholderText("http://127.0.0.1:8080")
        form.addRow("AI 服务地址", self.llm_url_input)

        self.model_input = QLineEdit(model_name)
        self.model_input.setPlaceholderText("qwen2.5-coder-1.5b.gguf")
        form.addRow("模型名称", self.model_input)

        self.server_path_input = QLineEdit(llama_server_path)
        self.server_path_input.setPlaceholderText("可选：llama-server 可执行路径（留空自动发现）")
        form.addRow("llama-server 路径", self.server_path_input)

        self.timeout_input = QSpinBox()
        self.timeout_input.setRange(5, 600)
        self.timeout_input.setValue(timeout_seconds)
        self.timeout_input.setSuffix(" 秒")
        form.addRow("请求超时", self.timeout_input)

        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def get_values(self) -> Tuple[str, str, int, str]:
        return (
            self.llm_url_input.text().strip(),
            self.model_input.text().strip(),
            int(self.timeout_input.value()),
            self.server_path_input.text().strip(),
        )


# ==================== 主窗口 ====================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.current_theme = "light"
        self.theme_tokens = THEMES[self.current_theme]
        self._tab_opacity_effect = None
        self._tab_switch_anim = None
        self._theme_fade_effect = None
        self._theme_fade_anim = None
        self._progress_anim = None

        self.request_timeout_seconds = 120

        self.logger = Logger(callback=self.append_log)
        self.grader = AIGrader(auto_start=False, status_callback=self.on_ai_status)

        self.init_ui()
        self.connect_signals()
        self.apply_theme(self.current_theme, animate=False)
        self.show()

        self.ai_starter = AIStarterThread(self.grader, self.logger)
        self.ai_starter.ready.connect(self.on_ai_ready)
        self.ai_starter.start()

        self.update_status_badge("⚙️ 初始化中...", "loading")
        self.setWindowTitle("eNSP 拓扑自动评分工具 v3.2 (文件夹完整配置版)")

        self.standard_folder_data = None
        self.student_folders_data = []
        self.rubric_json = None
        self.grading_results = {}

    def _safe_int(self, value, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _normalize_rubric_json(self, rubric_json: dict) -> Tuple[Optional[dict], Optional[str], bool]:
        if not isinstance(rubric_json, dict):
            return None, "评分依据 JSON 顶层必须是对象。", False

        rubric_items = rubric_json.get("rubric", [])
        if not isinstance(rubric_items, list) or not rubric_items:
            return None, "评分依据必须包含非空 rubric 数组。", False

        normalized_items = []
        changed = False

        for idx, item in enumerate(rubric_items, start=1):
            if not isinstance(item, dict):
                return None, f"rubric 第 {idx} 项必须是对象。", False

            name = str(item.get("name", "")).strip()
            if not name:
                return None, f"rubric 第 {idx} 项缺少 name。", False

            points = self._safe_int(item.get("points", 0), 0)
            if points <= 0:
                return None, f"rubric 第 {idx} 项 points 必须是正整数。", False

            criteria = item.get("criteria", [])
            if not isinstance(criteria, list):
                criteria = [str(criteria)] if criteria else []
                changed = True

            normalized_criteria = []
            for c in criteria:
                c_text = str(c).strip()
                if c_text:
                    normalized_criteria.append(c_text)

            if normalized_criteria != criteria:
                changed = True

            normalized_item = {
                "name": name,
                "points": points,
                "criteria": normalized_criteria,
            }
            normalized_items.append(normalized_item)

            if item.get("name") != name or self._safe_int(item.get("points", 0), 0) != points:
                changed = True

        points_sum = sum(item["points"] for item in normalized_items)
        header_total = self._safe_int(rubric_json.get("total_score", 0), 0)
        if header_total != points_sum:
            changed = True

        normalized_rubric = {
            "total_score": points_sum,
            "rubric": normalized_items,
        }

        if "note" in rubric_json:
            normalized_rubric["note"] = rubric_json["note"]

        return normalized_rubric, None, changed

    def _align_rubric_total_to_target(self, rubric_json: dict, target_total: int) -> Tuple[Optional[dict], Optional[str], bool]:
        if not isinstance(rubric_json, dict):
            return None, "评分依据 JSON 顶层必须是对象。", False

        rubric_items = rubric_json.get("rubric", [])
        if not isinstance(rubric_items, list) or not rubric_items:
            return None, "评分依据必须包含非空 rubric 数组。", False

        if target_total <= 0:
            return None, "目标总分必须是正整数。", False

        item_count = len(rubric_items)
        if target_total < item_count:
            return None, f"总分 {target_total} 小于评分项数量 {item_count}，无法保证每项至少 1 分。", False

        normalized_items = []
        for item in rubric_items:
            if not isinstance(item, dict):
                return None, "rubric 项格式无效。", False

            name = str(item.get("name", "")).strip()
            if not name:
                return None, "rubric 存在缺少 name 的项目。", False

            criteria = item.get("criteria", [])
            if not isinstance(criteria, list):
                criteria = [str(criteria)] if criteria else []

            normalized_items.append({
                "name": name,
                "points": max(1, self._safe_int(item.get("points", 1), 1)),
                "criteria": [str(c).strip() for c in criteria if str(c).strip()],
            })

        original_points = [item["points"] for item in normalized_items]
        original_total = sum(original_points)

        if original_total == target_total:
            aligned_rubric = {
                "total_score": target_total,
                "rubric": normalized_items,
            }
            if "note" in rubric_json:
                aligned_rubric["note"] = rubric_json["note"]
            return aligned_rubric, None, False

        base_total = item_count
        distributable = target_total - base_total

        weighted_parts = []
        raw_weights = []
        for p in original_points:
            raw = max(0, p - 1)
            raw_weights.append(raw)

        raw_sum = sum(raw_weights)
        if raw_sum <= 0:
            for _ in original_points:
                weighted_parts.append(0)
        else:
            allocated = 0
            fractions = []
            for idx, raw in enumerate(raw_weights):
                exact = distributable * raw / raw_sum
                floor_val = int(exact)
                weighted_parts.append(floor_val)
                allocated += floor_val
                fractions.append((exact - floor_val, idx))

            remain = distributable - allocated
            fractions.sort(key=lambda x: x[0], reverse=True)
            for _, idx in fractions[:remain]:
                weighted_parts[idx] += 1

        aligned_points = [1 + extra for extra in weighted_parts]

        current_total = sum(aligned_points)
        delta = target_total - current_total
        if delta != 0:
            aligned_points[-1] += delta

        if any(p <= 0 for p in aligned_points) or sum(aligned_points) != target_total:
            return None, "无法将评分项分值稳定对齐到目标总分。", False

        changed = aligned_points != original_points

        aligned_items = []
        for item, points in zip(normalized_items, aligned_points):
            aligned_items.append({
                "name": item["name"],
                "points": points,
                "criteria": item["criteria"],
            })

        aligned_rubric = {
            "total_score": target_total,
            "rubric": aligned_items,
        }
        if "note" in rubric_json:
            aligned_rubric["note"] = rubric_json["note"]

        return aligned_rubric, None, changed

    def append_log(self, message: str):
        if hasattr(self, 'log_text') and self.log_text:
            self.log_text.append(message)
        elif hasattr(self, "_log_buffer"):
            if not hasattr(self, "_log_buffer"):
                self._log_buffer = []
            self._log_buffer.append(message)

    def _flush_log_buffer(self):
        if hasattr(self, '_log_buffer') and self._log_buffer:
            for msg in self._log_buffer:
                self.log_text.append(msg)
            self._log_buffer.clear()

    def clear_log(self):
        self.log_text.clear()
        self.logger.info("日志已清空")

    def update_status_badge(self, text: str, state: str = "info"):
        self.ai_status_label.setText(text)
        self.ai_status_label.setProperty("state", state)
        self.ai_status_label.style().unpolish(self.ai_status_label)
        self.ai_status_label.style().polish(self.ai_status_label)

    def on_ai_status(self, message: str):
        msg = message.strip()
        if "❌" in msg or "失败" in msg or "超时" in msg:
            state = "error"
        elif "✅" in msg or "就绪" in msg or "运行" in msg:
            state = "ok"
        elif "⏳" in msg or "启动" in msg or "初始化" in msg:
            state = "loading"
        else:
            state = "info"
        self.update_status_badge(msg, state)

    def on_ai_ready(self, success: bool):
        if success:
            self.update_status_badge("✅ AI 服务就绪", "ok")
            self.logger.success("AI 服务就绪")
        else:
            self.update_status_badge("⚠️ AI 服务未就绪", "error")
            self.logger.error("AI 服务未就绪")

    def _wrap_in_card(self, content_widget: QWidget, title: str) -> QWidget:
        card = QWidget()
        card.setObjectName("CardPanel")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(10)

        title_label = QLabel(title)
        title_label.setProperty("role", "section-title")
        card_layout.addWidget(title_label)
        card_layout.addWidget(content_widget)

        return card

    def init_ui(self):
        self.resize(1600, 920)

        menubar = self.menuBar()
        file_menu = menubar.addMenu("文件")
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

        settings_menu = menubar.addMenu("设置")
        open_settings_action = QAction("打开设置", self)
        open_settings_action.triggered.connect(self.open_settings)
        settings_menu.addAction(open_settings_action)

        view_menu = menubar.addMenu("视图")
        self.toggle_theme_action = QAction("切换到深色模式", self)
        self.toggle_theme_action.setShortcut("Ctrl+T")
        self.toggle_theme_action.triggered.connect(self.toggle_theme)
        view_menu.addAction(self.toggle_theme_action)

        help_menu = menubar.addMenu("帮助")
        usage_action = QAction("使用说明", self)
        usage_action.triggered.connect(self.show_usage)
        help_menu.addAction(usage_action)

        about_action = QAction("关于", self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

        main_widget = QWidget()
        main_widget.setObjectName("RootWidget")
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(12)

        top_status_bar = QWidget()
        top_status_bar.setObjectName("TopStatusBar")
        status_layout = QHBoxLayout(top_status_bar)
        status_layout.setContentsMargins(10, 6, 10, 6)
        status_layout.setSpacing(10)

        status_title = QLabel("AI 服务状态")
        status_title.setProperty("role", "section-title")
        status_layout.addWidget(status_title)

        self.ai_status_label = QLabel("")
        self.ai_status_label.setObjectName("StatusBadge")
        self.ai_status_label.setProperty("state", "loading")
        self.ai_status_label.setMinimumWidth(220)
        self.ai_status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self.ai_status_label)

        status_layout.addStretch()
        main_layout.addWidget(top_status_bar)

        page_widget = QWidget()
        page_widget.setObjectName("PageWidget")
        page_layout = QVBoxLayout(page_widget)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(12)

        # 1) 标准答案 + 评分依据
        standard_content = QWidget()
        standard_layout = QVBoxLayout(standard_content)
        standard_layout.setContentsMargins(0, 0, 0, 0)
        standard_layout.setSpacing(10)

        standard_layout.addWidget(QLabel("标准答案文件夹"))
        self.load_standard_btn = QPushButton("📂 选择标准答案文件夹")
        self.load_standard_btn.clicked.connect(self.load_standard_answer)
        standard_layout.addWidget(self.load_standard_btn)

        self.standard_folder_label = QLabel("(未加载)")
        self.standard_folder_label.setProperty("role", "hint")
        standard_layout.addWidget(self.standard_folder_label)

        self.standard_info_label = QLabel("")
        self.standard_info_label.setProperty("role", "hint")
        standard_layout.addWidget(self.standard_info_label)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("评分依据模式"))
        self.rubric_mode_combo = QComboBox()
        self.rubric_mode_combo.addItem("自动生成评分依据")
        self.rubric_mode_combo.addItem("手动输入评分依据")
        mode_row.addWidget(self.rubric_mode_combo)
        mode_row.addStretch()
        standard_layout.addLayout(mode_row)

        self.requirement_prompt_text = QTextEdit()
        self.requirement_prompt_text.setPlaceholderText("可选：补充评分偏好（可留空）")
        self.requirement_prompt_text.setMinimumHeight(72)
        self.requirement_prompt_text.setMaximumHeight(96)
        standard_layout.addWidget(self.requirement_prompt_text)

        score_row = QHBoxLayout()
        score_row.addWidget(QLabel("总分"))
        self.total_score_input = QLineEdit("")
        self.total_score_input.setPlaceholderText("请输入总分（如：10）")
        score_row.addWidget(self.total_score_input)
        standard_layout.addLayout(score_row)

        self.generate_rubric_btn = QPushButton("✨ AI 生成评分依据")
        self.generate_rubric_btn.clicked.connect(self.generate_rubric)
        standard_layout.addWidget(self.generate_rubric_btn)

        rubric_title = QLabel("评分依据 (JSON)")
        rubric_title.setProperty("role", "section-title")
        standard_layout.addWidget(rubric_title)

        self.rubric_json_text = QTextEdit()
        self.rubric_json_text.setPlaceholderText("在此输入或修改 JSON 格式的评分依据")
        self.rubric_json_text.setMinimumHeight(220)
        standard_layout.addWidget(self.rubric_json_text)

        standard_card = self._wrap_in_card(standard_content, "标准答案与评分依据")

        # 2) 学生答案
        student_content = QWidget()
        student_layout = QVBoxLayout(student_content)
        student_layout.setContentsMargins(0, 0, 0, 0)
        student_layout.setSpacing(10)

        load_btn_layout = QHBoxLayout()
        load_btn_layout.addWidget(QLabel("学生答案文件夹"))
        self.load_student_btn = QPushButton("📂 添加学生")
        self.load_student_btn.clicked.connect(self.load_student_folders)
        load_btn_layout.addWidget(self.load_student_btn)

        self.load_student_multi_btn = QPushButton("📂 批量添加（父目录）")
        self.load_student_multi_btn.clicked.connect(self.load_student_folders_multi)
        load_btn_layout.addWidget(self.load_student_multi_btn)

        self.clear_student_btn = QPushButton("🗑️ 清空")
        self.clear_student_btn.clicked.connect(self.clear_students)
        load_btn_layout.addWidget(self.clear_student_btn)
        student_layout.addLayout(load_btn_layout)

        self.student_list = QListWidget()
        self.student_list.setMinimumHeight(220)
        student_layout.addWidget(self.student_list)

        student_card = self._wrap_in_card(student_content, "学生答案")

        # 3) 评分控制
        control_content = QWidget()
        control_layout = QVBoxLayout(control_content)
        control_layout.setContentsMargins(0, 0, 0, 0)
        control_layout.setSpacing(10)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        control_layout.addWidget(self.progress_bar)

        self.start_grading_btn = QPushButton("🚀 开始评分")
        self.start_grading_btn.setProperty("role", "primary")
        self.start_grading_btn.clicked.connect(self.start_grading)
        control_layout.addWidget(self.start_grading_btn)

        control_card = self._wrap_in_card(control_content, "评分控制")

        # 4) 评分结果
        result_content = QWidget()
        result_layout = QVBoxLayout(result_content)
        result_layout.setContentsMargins(0, 0, 0, 0)
        result_layout.setSpacing(10)

        self.result_list = QListWidget()
        self.result_list.setMinimumHeight(220)
        result_layout.addWidget(self.result_list)

        action_layout = QHBoxLayout()
        self.export_selected_btn = QPushButton("📤 导出选中")
        self.export_selected_btn.clicked.connect(self.export_selected)
        self.export_all_btn = QPushButton("📤 导出全部")
        self.export_all_btn.clicked.connect(self.export_all)
        self.export_selected_btn.setEnabled(False)
        self.export_all_btn.setEnabled(False)
        action_layout.addWidget(self.export_selected_btn)
        action_layout.addWidget(self.export_all_btn)
        result_layout.addLayout(action_layout)

        result_card = self._wrap_in_card(result_content, "评分结果")

        # 5) 系统日志
        log_content = QWidget()
        log_layout = QVBoxLayout(log_content)
        log_layout.setContentsMargins(0, 0, 0, 0)
        log_layout.setSpacing(10)

        log_header_layout = QHBoxLayout()
        log_header_layout.addWidget(QLabel("日志"))
        self.clear_log_btn = QPushButton("清空")
        self.clear_log_btn.clicked.connect(self.clear_log)
        log_header_layout.addWidget(self.clear_log_btn)
        log_header_layout.addStretch()
        log_layout.addLayout(log_header_layout)

        self.log_text = QTextEdit()
        self.log_text.setObjectName("LogText")
        self.log_text.setReadOnly(True)
        self.log_text.setMinimumHeight(220)
        log_layout.addWidget(self.log_text)

        log_card = self._wrap_in_card(log_content, "系统日志")

        top_row = QHBoxLayout()
        left_col = QVBoxLayout()
        right_col = QVBoxLayout()

        left_col.addWidget(standard_card)
        right_col.addWidget(student_card)
        right_col.addWidget(control_card)

        top_row.addLayout(left_col, 3)
        top_row.addLayout(right_col, 2)

        bottom_row = QHBoxLayout()
        bottom_row.addWidget(result_card, 3)
        bottom_row.addWidget(log_card, 2)

        page_layout.addLayout(top_row, 3)
        page_layout.addLayout(bottom_row, 2)

        main_layout.addWidget(page_widget)


        self._flush_log_buffer()

    def apply_theme(self, theme_name: str, animate: bool = True):
        if theme_name not in THEMES:
            return
        self.current_theme = theme_name
        self.theme_tokens = THEMES[theme_name]
        self.setStyleSheet(build_stylesheet(self.theme_tokens))

        mode_text = "切换到浅色模式" if theme_name == "dark" else "切换到深色模式"
        if hasattr(self, "toggle_theme_action"):
            self.toggle_theme_action.setText(mode_text)

        for i in range(self.result_list.count()):
            item = self.result_list.item(i)
            data = item.data(Qt.ItemDataRole.UserRole)
            if not data:
                continue
            _, result = data
            total_score = result.get("total_score", 0)
            item.setForeground(QColor(score_color(self.theme_tokens, total_score)))

        if animate:
            self._animate_theme_transition()

    def toggle_theme(self):
        next_theme = "dark" if self.current_theme == "light" else "light"
        self.apply_theme(next_theme, animate=True)

    def _animate_theme_transition(self):
        self._theme_fade_effect = QGraphicsOpacityEffect(self.centralWidget())
        self.centralWidget().setGraphicsEffect(self._theme_fade_effect)
        self._theme_fade_anim = QPropertyAnimation(self._theme_fade_effect, b"opacity", self)
        self._theme_fade_anim.setDuration(220)
        self._theme_fade_anim.setStartValue(0.65)
        self._theme_fade_anim.setEndValue(1.0)
        self._theme_fade_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._theme_fade_anim.finished.connect(lambda: self.centralWidget().setGraphicsEffect(None))
        self._theme_fade_anim.start()

    def connect_signals(self):
        self.result_list.itemClicked.connect(self.show_detail)
        self.rubric_mode_combo.currentIndexChanged.connect(self.update_rubric_mode_ui)
        self.update_rubric_mode_ui()

    def is_auto_rubric_mode(self) -> bool:
        return self.rubric_mode_combo.currentIndex() == 0

    def update_rubric_mode_ui(self):
        is_auto_mode = self.is_auto_rubric_mode()
        self.total_score_input.setEnabled(is_auto_mode)
        self.requirement_prompt_text.setEnabled(False)
        self.generate_rubric_btn.setEnabled(is_auto_mode)

        if is_auto_mode:
            self.total_score_input.setPlaceholderText("请输入总分（如：10）")
            self.requirement_prompt_text.setPlaceholderText("可选：补充评分偏好（可留空）")
            self.rubric_json_text.setPlaceholderText("在此输入或修改 JSON 格式的评分依据")
        else:
            self.total_score_input.setPlaceholderText("手动模式下无需总分输入")
            self.requirement_prompt_text.setPlaceholderText("手动模式下无需填写需求提示词")
            self.rubric_json_text.setPlaceholderText(
                "请直接输入完整评分依据 JSON（可粘贴后修改），然后开始评分"
            )

    def load_standard_answer(self):
        folder_path = QFileDialog.getExistingDirectory(
            self, "选择标准答案文件夹"
        )

        if folder_path:
            self.logger.info(f"加载标准答案: {folder_path}")

            data = ConfigExtractor.extract_folder(folder_path, self.logger)

            if "error" in data:
                QMessageBox.warning(self, "加载失败", data["error"])
            else:
                self.standard_folder_data = data
                self.standard_folder_label.setText(os.path.basename(folder_path))

                topo = data["topo_data"]
                configs = data["configs"]

                info = f"{len(topo['devices'])} 设备, {len(configs)} 配置"
                self.standard_info_label.setText(info)

                QMessageBox.information(
                    self, "成功", f"已加载:\n{len(topo['devices'])} 个设备拓扑\n{len(configs)} 个完整配置"
                )

    def load_student_folders(self):
        """添加单个学生文件夹"""
        folder_path = QFileDialog.getExistingDirectory(
            self, "选择学生答案文件夹"
        )

        if folder_path:
            self._add_student_folder(folder_path)
            self.update_student_count()

    def load_student_folders_multi(self):
        """批量添加学生文件夹（选择父目录）"""
        parent_path = QFileDialog.getExistingDirectory(
            self, "选择包含多个学生答案的父目录"
        )

        if not parent_path:
            return

        items = os.listdir(parent_path)
        added_count = 0

        for item in items:
            sub_path = os.path.join(parent_path, item)
            if not os.path.isdir(sub_path):
                continue

            sub_items = os.listdir(sub_path)
            has_topo = any(f.endswith('.topo') for f in sub_items)
            has_subdirs = any(os.path.isdir(os.path.join(sub_path, f)) for f in sub_items)

            if has_topo and has_subdirs:
                self._add_student_folder(sub_path)
                added_count += 1

        if added_count > 0:
            self.logger.success(f"批量添加 {added_count} 个学生文件夹")
            self.update_student_count()
        else:
            self.logger.warning("未找到有效的学生文件夹")

    def _add_student_folder(self, folder_path: str):
        self.logger.info(f"添加学生: {folder_path}")

        data = ConfigExtractor.extract_folder(folder_path, self.logger)

        if "error" in data:
            QMessageBox.warning(self, "加载失败", f"{folder_path}\n{data['error']}")
        else:
            self.student_folders_data.append(data)

            item = QListWidgetItem(f"• {os.path.basename(folder_path)}")
            item.setData(Qt.ItemDataRole.UserRole, data)
            self.student_list.addItem(item)

    def clear_students(self):
        self.student_list.clear()
        self.student_folders_data.clear()
        self.logger.info("清空学生列表")
        self.update_student_count()

    def update_student_count(self):
        count = len(self.student_folders_data)
        self.load_student_btn.setText(f"📂 添加学生 ({count} 个)")

    def generate_rubric(self):
        if not self.is_auto_rubric_mode():
            QMessageBox.information(
                self, "提示",
                "当前为手动输入评分依据模式，请直接在“评分依据 (JSON)”中输入或修改评分依据。"
            )
            self.rubric_json_text.setFocus()
            return

        score_text = self.total_score_input.text().strip()
        requirement_prompt = self.requirement_prompt_text.toPlainText().strip()

        if not score_text:
            QMessageBox.warning(
                self, "输入错误",
                "请输入总分（必须是整数，如：10、20、100）"
            )
            self.total_score_input.setFocus()
            return

        try:
            total_score = int(score_text)
            if total_score <= 0:
                raise ValueError("总分必须大于0")
        except ValueError:
            QMessageBox.warning(
                self, "输入错误",
                "总分必须是正整数（如：10、20、100）"
            )
            self.total_score_input.setFocus()
            return

        if not self.standard_folder_data:
            QMessageBox.warning(self, "错误", "请先加载标准答案文件夹！")
            return

        self.logger.info(f"生成评分依据 JSON: 总分 {total_score}")

        self.rubric_json_text.setPlainText("正在生成...")

        self.generate_thread = GenerateRubricThread(
            self.grader,
            self.standard_folder_data,
            total_score,
            self.logger,
            requirement_prompt=requirement_prompt,
            timeout_seconds=self.request_timeout_seconds,
        )
        self.generate_thread.finished.connect(self.on_rubric_generated)
        self.generate_thread.start()

    def on_rubric_generated(self, rubric_json: dict):
        if "error" in rubric_json:
            QMessageBox.warning(self, "生成失败", rubric_json["error"])
            self.rubric_json_text.setPlainText("")
        else:
            target_total = self._safe_int(self.total_score_input.text().strip(), 0)
            normalized_rubric, rubric_error, _ = self._normalize_rubric_json(rubric_json)
            if rubric_error:
                QMessageBox.warning(self, "生成失败", rubric_error)
                self.rubric_json_text.setPlainText("")
                return

            aligned_rubric, align_error, align_changed = self._align_rubric_total_to_target(normalized_rubric, target_total)
            if align_error:
                QMessageBox.warning(self, "生成失败", align_error)
                self.rubric_json_text.setPlainText("")
                return

            total_from_input = target_total
            total_from_rubric = sum(item.get("points", 0) for item in aligned_rubric.get("rubric", []))
            total_header = aligned_rubric.get("total_score", 0)

            if total_from_rubric != total_header:
                self.logger.warning(f"warning: 总分不匹配！total_score字段={total_header}, 但各项points之和={total_from_rubric}")

            if total_from_rubric != total_from_input:
                self.logger.warning(f"warning: 您输入的总分={total_from_input}, 但AI生成的各项points之和={total_from_rubric}")

            if align_changed:
                raw_total = sum(self._safe_int(item.get("points", 0), 0) for item in rubric_json.get("rubric", []))
                self.logger.warning(f"评分依据总分已对齐：{raw_total} -> {target_total}")

            self.rubric_json = aligned_rubric
            self.rubric_json_text.setPlainText(
                json.dumps(aligned_rubric, ensure_ascii=False, indent=2)
            )
            self.logger.success(f"生成了 {len(aligned_rubric.get('rubric', []))} 个评分项（总分共 {total_from_rubric} 分）")

    def get_rubric_json(self) -> Optional[dict]:
        text = self.rubric_json_text.toPlainText().strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            self.logger.error(f"JSON 解析失败: {str(e)}")
            return None

    def start_grading(self):
        rubric_json = self.get_rubric_json()

        if not self.standard_folder_data:
            QMessageBox.warning(self, "错误", "请先加载标准答案文件夹！")
            return

        if not self.student_folders_data:
            QMessageBox.warning(self, "错误", "请先添加学生答案文件夹！")
            return

        if not rubric_json:
            if self.is_auto_rubric_mode():
                score_text = self.total_score_input.text().strip()
                requirement_prompt = self.requirement_prompt_text.toPlainText().strip()

                if not score_text:
                    QMessageBox.warning(self, "错误", "自动模式下请先输入总分，再点击“AI 生成评分依据”。")
                    self.total_score_input.setFocus()
                    return

                if not requirement_prompt:
                    QMessageBox.warning(self, "错误", "自动模式下请先填写评分需求与 AI 提示词，再生成评分依据。")
                    self.requirement_prompt_text.setFocus()
                    return

                QMessageBox.warning(self, "错误", "未检测到评分依据 JSON，请先点击“AI 生成评分依据”。")
                return

            QMessageBox.warning(self, "错误", "手动模式下请先输入有效的评分依据 JSON。")
            self.rubric_json_text.setFocus()
            return

        normalized_rubric, rubric_error, rubric_changed = self._normalize_rubric_json(rubric_json)
        if rubric_error:
            QMessageBox.warning(self, "错误", rubric_error)
            self.rubric_json_text.setFocus()
            return

        if self.is_auto_rubric_mode():
            target_total = self._safe_int(self.total_score_input.text().strip(), 0)
            aligned_rubric, align_error, align_changed = self._align_rubric_total_to_target(normalized_rubric, target_total)
            if align_error:
                QMessageBox.warning(self, "错误", align_error)
                self.rubric_json_text.setFocus()
                return
            if align_changed and self.logger:
                old_total = sum(self._safe_int(item.get("points", 0), 0) for item in normalized_rubric.get("rubric", []))
                self.logger.warning(f"评分前总分兜底对齐：{old_total} -> {target_total}")
            rubric_json = aligned_rubric
            rubric_changed = rubric_changed or align_changed
        else:
            rubric_json = normalized_rubric

        if rubric_changed and self.logger:
            self.logger.warning("评分依据已归一化：points 已校正为正整数，total_score 按 points 求和重算。")

        self.rubric_json = rubric_json
        self.rubric_json_text.setPlainText(json.dumps(rubric_json, ensure_ascii=False, indent=2))

        self.logger.info(
            f"开始评分: {len(self.student_folders_data)} 个学生, "
            f"{len(rubric_json.get('rubric', []))} 个评分项"
        )

        self.start_grading_btn.setEnabled(False)
        self.result_list.clear()
        self.grading_results.clear()

        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, len(self.student_folders_data))
        self.progress_bar.setValue(0)

        self.grading_thread = GradingThread(
            self.grader, rubric_json, self.standard_folder_data,
            self.student_folders_data, self.logger,
            timeout_seconds=self.request_timeout_seconds,
        )
        self.grading_thread.progress_update.connect(self.on_progress)
        self.grading_thread.result_ready.connect(self.on_result)
        self.grading_thread.finished.connect(self.on_finished)
        self.grading_thread.start()

    def open_settings(self):
        dialog = SettingsDialog(
            llm_url=self.grader.llm_url,
            model_name=self.grader.model,
            timeout_seconds=self.request_timeout_seconds,
            llama_server_path=self.grader.llama_server_path or "",
            parent=self,
        )

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        llm_url, model_name, timeout_seconds, server_path = dialog.get_values()

        if not llm_url:
            QMessageBox.warning(self, "设置错误", "AI 服务地址不能为空")
            return
        if not model_name:
            QMessageBox.warning(self, "设置错误", "模型名称不能为空")
            return

        self.grader.llm_url = llm_url.rstrip("/")
        self.grader.model = model_name
        self.grader.llama_server_path = server_path or None
        self.request_timeout_seconds = timeout_seconds

        server_label = self.grader.llama_server_path or "自动发现"
        self.logger.info(
            f"设置已更新: 服务={self.grader.llm_url}, 模型={self.grader.model}, 超时={self.request_timeout_seconds}s, server={server_label}"
        )

    def on_progress(self, current, total):
        if not self._progress_anim:
            self._progress_anim = QPropertyAnimation(self.progress_bar, b"value", self)
            self._progress_anim.setDuration(220)
            self._progress_anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._progress_anim.stop()
        self._progress_anim.setStartValue(self.progress_bar.value())
        self._progress_anim.setEndValue(current)
        self._progress_anim.start()

    def on_result(self, results: dict):
        self.grading_results = results

        for folder_name, result in results.items():
            total_score = result.get("total_score", 0)
            summary = result.get("summary", "")

            item = QListWidgetItem(f"{folder_name} - {total_score}分 - {summary}")

            item.setForeground(QColor(score_color(self.theme_tokens, total_score)))
            item.setData(Qt.ItemDataRole.UserRole, (folder_name, result))

            self.result_list.addItem(item)

        self.logger.success(f"评分完成: {len(results)} 个学生")

    def on_finished(self):
        self.start_grading_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.export_selected_btn.setEnabled(True)
        self.export_all_btn.setEnabled(True)

    def show_detail(self, item):
        folder_name, result = item.data(Qt.ItemDataRole.UserRole)
        dialog = DetailDialog(folder_name, result, self.theme_tokens, self)
        dialog.exec()

    def export_selected(self):
        selected_items = self.result_list.selectedItems()

        if not selected_items:
            QMessageBox.warning(self, "提示", "请先选择要导出的学生！")
            return

        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出结果", "", "JSON (*.json)"
        )

        if filepath:
            results = []
            for item in selected_items:
                folder_name, result = item.data(Qt.ItemDataRole.UserRole)
                results.append({"folder": folder_name, **result})

            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)

                self.logger.success(f"导出 {len(results)} 个学生")
                QMessageBox.information(
                    self, "成功",
                    f"已导出 {len(results)} 个学生到：{filepath}"
                )
            except Exception as e:
                self.logger.error(f"导出失败: {str(e)}")
                QMessageBox.warning(self, "错误", str(e))

    def export_all(self):
        filepath, _ = QFileDialog.getSaveFileName(
            self, "导出结果", "", "JSON (*.json)"
        )

        if filepath:
            results = [
                {"folder": folder_name, **result}
                for folder_name, result in self.grading_results.items()
            ]

            try:
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)

                self.logger.success(f"导出全部 {len(results)} 个学生")
                QMessageBox.information(
                    self, "成功",
                    f"已导出全部 {len(results)} 个学生到：{filepath}"
                )
            except Exception as e:
                self.logger.error(f"导出失败: {str(e)}")
                QMessageBox.warning(self, "错误", str(e))

    def show_usage(self):
        QMessageBox.information(
            self, "使用说明",
            "v3.2 文件夹完整配置版\n\n"
            "1. 先选择标准答案文件夹（包含 .topo + 设备配置）\n"
            "2. 选择评分依据模式：自动生成 或 手动输入\n"
            "3. 自动模式：输入总分，点击 AI 生成评分依据（生成后可手动修改）\n"
            "4. 手动模式：直接输入完整评分依据 JSON\n"
            "5. 添加学生答案文件夹（同样包含 .topo + 配置）\n"
            "6. 点击开始评分，完成后在同页查看结果与日志\n"
            "7. 可导出选中或全部评分结果\n"
            "8. 如需调整服务地址/模型/超时，请使用菜单“设置”"
        )

    def show_about(self):
        QMessageBox.about(
            self, "关于",
            "eNSP 拓扑自动评分工具\n\n"
            "版本: 3.2 (文件夹完整配置版)\n"
            "作者: HookCola\n\n"
            "功能:\n"
            "- 文件夹方式加载标准答案+.topo\n"
            "- 自动提取 vrpcfg.zip 完整配置\n"
            "- AI 同时分析拓扑+配置\n"
            "- temperature=0 确保一致性\n"
            "- 完整日志输出"
        )

    def closeEvent(self, event):
        self.logger.info("关闭程序...")
        self.grader.shutdown()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec_())
