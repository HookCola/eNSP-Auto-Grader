__all__ = ['AIGrader']

import requests
import json
import subprocess
import time
import os
import shutil
from typing import Dict, Tuple, Optional, Callable
import sys
import re


class AIGrader:
    """AI 评分器 - 支持延迟自动启动 llama.cpp server"""

    def __init__(self, llm_url: str = "http://127.0.0.1:8080",
                 model: str = "qwen2.5-coder-1.5b.gguf",
                 status_callback: Optional[Callable[[str], None]] = None,
                 auto_start: bool = True,
                 llama_server_path: Optional[str] = None):
        """
        初始化 AI 评分器

        Args:
            llm_url: llama.cpp 服务地址
            model: 使用的模型名称或文件名
            status_callback: 状态回调函数
            auto_start: 是否自动启动 llama.cpp server（默认 True）
                         设置为 False 后，可外部手动调用 start_server() 实现后台启动
            llama_server_path: 可选的 llama-server 可执行路径（优先级最高）
        """
        self.llm_url = llm_url.rstrip("/")
        self.model = model
        self.status_callback = status_callback
        self.server_process = None
        self.llama_server_path = llama_server_path.strip() if llama_server_path else None
        self.model_path = self._find_model_path()

        if auto_start:
            self._ensure_server_running()

    def _log(self, message: str):
        if self.status_callback:
            self.status_callback(message)

    def _base_dir(self) -> str:
        if getattr(sys, 'frozen', False):
            return sys._MEIPASS
        current_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.dirname(current_dir)

    def _find_llama_server_executable(self) -> Optional[str]:
        if self.llama_server_path and os.path.exists(self.llama_server_path):
            return self.llama_server_path

        base_dir = self._base_dir()
        local_candidates = [
            os.path.join(base_dir, "llama_cpp", "llama-server.exe"),
            os.path.join(base_dir, "llama_cpp", "llama-server"),
            os.path.join(base_dir, "llama-server.exe"),
            os.path.join(base_dir, "llama-server"),
        ]

        for path in local_candidates:
            if os.path.exists(path):
                return path

        for binary in ["llama-server.exe", "llama-server"]:
            found = shutil.which(binary)
            if found:
                return found

        return None

    def _find_model_path(self) -> Optional[str]:
        base_dir = self._base_dir()
        model_root = os.path.join(base_dir, "llama_cpp", "models")

        explicit = os.environ.get("LLAMA_CPP_MODEL")
        if explicit and os.path.exists(explicit):
            return explicit

        if os.path.exists(model_root):
            for file_name in os.listdir(model_root):
                if file_name.lower().endswith(".gguf"):
                    return os.path.join(model_root, file_name)

        return None

    def _extract_host_port(self) -> Tuple[str, int]:
        from urllib.parse import urlparse

        parsed = urlparse(self.llm_url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 8080
        return host, port

    def _strip_json_code_block(self, content: str) -> str:
        text = content.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        return text.strip()

    def check_server_running(self) -> bool:
        try:
            response = requests.get(f"{self.llm_url}/health", timeout=2)
            if response.status_code == 200:
                return True
        except Exception:
            pass

        try:
            response = requests.get(f"{self.llm_url}/v1/models", timeout=2)
            return response.status_code == 200
        except Exception:
            return False

    def start_server(self) -> bool:
        server_path = self._find_llama_server_executable()

        if self.llama_server_path and not os.path.exists(self.llama_server_path):
            self._log(f"❌ 设置的 llama-server 路径无效: {self.llama_server_path}")
            return False

        if not server_path:
            self._log("❌ 未找到 llama-server 可执行文件")
            self._log("   请将 llama-server 放到 llama_cpp/ 目录、加入 PATH，或在设置中指定路径")
            return False

        if not self.model_path:
            self._log("❌ 未找到 GGUF 模型文件")
            self._log("   请将模型放到 llama_cpp/models/ 或设置环境变量 LLAMA_CPP_MODEL")
            return False

        try:
            host, port = self._extract_host_port()

            cmd = [
                server_path,
                "-m", self.model_path,
                "--host", host,
                "--port", str(port),
            ]

            self._log(f"ℹ️ 使用 llama-server: {server_path}")
            self._log(f"ℹ️ 使用模型路径: {self.model_path}")

            popen_kwargs = {
                "stdout": subprocess.DEVNULL,
                "stderr": subprocess.DEVNULL,
            }
            if sys.platform.startswith("win"):
                popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW

            self.server_process = subprocess.Popen(
                cmd,
                **popen_kwargs
            )
            self._log(f"✅ 正在启动 AI 服务... (进程ID: {self.server_process.pid})")

            max_wait = 20
            for i in range(max_wait):
                if self.check_server_running():
                    self._log("✅ AI 服务已就绪")
                    return True
                time.sleep(1)
                if i < max_wait - 1:
                    self._log(f"⏳ 等待 AI 服务启动... ({i + 1}/{max_wait}s)")

            self._log("❌ AI 服务启动超时")
            return False

        except Exception as e:
            self._log(f"❌ 启动 AI 服务失败: {str(e)}")
            return False

    def _ensure_server_running(self):
        if self.check_server_running():
            self._log("✅ AI 服务已运行")
            return

        self._log("⚠️  AI 服务未运行，正在启动...")
        if not self.start_server():
            self._log("❌ 自动启动失败，请手动启动 llama-server")

    def shutdown(self):
        if self.server_process:
            self._log("🛑 正在关闭 AI 服务...")
            self.server_process.terminate()
            try:
                self.server_process.wait(timeout=5)
                self._log("✅ AI 服务已关闭")
            except Exception:
                self.server_process.kill()
                self._log("✅ AI 服务已强制关闭")
            self.server_process = None

    def generate_json(self, prompt: str, timeout: int = 120,
                      temperature: float = 0.0, top_p: float = 0.9) -> Dict:
        response = requests.post(
            f"{self.llm_url}/v1/chat/completions",
            json={
                "model": self.model,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "temperature": temperature,
                "top_p": top_p,
                "response_format": {"type": "json_object"}
            },
            timeout=timeout
        )

        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        content = self._strip_json_code_block(content)
        return json.loads(content)

    def _build_prompt(self, standard_answer: str, student_config: str, score_points: int) -> str:
        prompt = f"""你是一个专业的华为网络实验评分助手。请根据标准答案和学生配置进行评分。

## 标准答案（期望配置）
{standard_answer}

## 学生配置（实际配置）
{student_config}

## 评分要求
1. 本题总分：{score_points} 分
2. 支持逻辑等效判断：
   - 静态路由的两种写法视为相同
   - VLAN 配置的不同表达方式视为相同
3. 严格按照配置内容评分，忽略无关配置
4. 根据得分比例给理由（如：完全正确、部分正确、完全错误）

## 评分规则
- 配置完全符合：得 {score_points} 分，理由：配置完全正确
- 配置部分符合：按完成度给 {score_points * 0.5:.0f}-{score_points - 1} 分，理由：缺少 [xxx] 配置
- 配置不符合：得 0 分，理由：配置错误或缺失

## 输出格式
请严格按以下 JSON 格式输出（不要包含任何其他文字）:
{{"score": 分数, "reason": "评分理由"}}
"""
        return prompt

    def grade(self, standard_answer: str, student_config: str, score_points: int) -> Tuple[int, str]:
        prompt = self._build_prompt(standard_answer, student_config, score_points)

        try:
            ai_output = self.generate_json(prompt, timeout=30, temperature=0.0, top_p=0.9)
            score = int(ai_output.get("score", 0))
            reason = ai_output.get("reason", "未知原因")
            return score, reason
        except requests.exceptions.RequestException as e:
            return 0, f"AI 评分失败: {str(e)}"
        except json.JSONDecodeError as e:
            return 0, f"AI 返回格式错误: {str(e)}"
        except Exception as e:
            return 0, f"未知错误: {str(e)}"

    def batch_grade(self, standard_answer: str, student_configs: Dict[str, str], score_points: int) -> Dict[str, Tuple[int, str]]:
        results = {}

        for ip, config in student_configs.items():
            score, reason = self.grade(standard_answer, config, score_points)
            results[ip] = (score, reason)

        return results


if __name__ == "__main__":
    grader = AIGrader()

    print("测试 AI 评分...")
    standard = """interface GE0/0/1
 port link-type access
 port default vlan 10"""

    student = """interface GE0/0/1
 port link-type access
 port default vlan 10"""

    score, reason = grader.grade(standard, student, 10)
    print(f"得分: {score}, 理由: {reason}")
