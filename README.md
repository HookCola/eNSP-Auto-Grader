# eNSP Auto Grader | eNSP自动评分

## 功能介绍
专门为老师和同学设计的完全本地化华为网络实验自动评分软件。

### 核心特性
- ✅ **零配置成本**: EXE 封装，无需 Python 环境
- ✅ **完全本地化**: 不调用云端 API，保护学生数据
- ✅ **自动启动 AI 服务**: 打开软件即可使用，无需手动启动服务
- ✅ **AI 智能评分**: 本地 llama.cpp + GGUF 模型
- ✅ **逻辑等效判断**: 支持配置的不同表达方式
- ✅ **批量导出**: 一键导出 JSON 报告
- ✅ **文件夹评分**: 直接读取 `.topo` + `vrpcfg.zip` 完整配置

## 待实现 / 待测试
- `Netmiko` 多线程采集设备配置：`core/ssh_client.py` 已预留，但尚未接入主流程，后续可用于直接从设备批量拉取配置并做测试

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 1. 准备 llama.cpp server
请在项目目录下准备以下文件：

- `llama_cpp/llama-server.exe`
- `llama_cpp/models/*.gguf`

程序启动时会自动检测并尝试启动 llama.cpp 服务。

### 2. 运行程序

```bash
python main.py
```

软件启动时会：
- ✅ 自动检测 AI 服务是否运行
- ✅ 如果未运行，自动启动服务
- ✅ 显示状态："✅ AI 服务已就绪"

### 3. 操作流程

1. **左栏 - 标准答案文件夹**
   - 选择包含 `.topo` 和各设备 `vrpcfg.zip` 的文件夹
   - 输入总分，生成或手动编辑评分依据 JSON

2. **中栏 - 学生答案文件夹**
   - 选择单个学生文件夹，或批量添加父目录下的学生文件夹

3. **右栏 - 查看评分报告**
   - 点击"开始评分"
   - 查看每个学生的得分、理由，并导出 JSON 结果

## 项目结构

```text
ensp_auto_grader/
├── main.py                     # 主程序（UI + 业务逻辑）
├── requirements.txt            # Python 依赖
├── build.py                    # 一键打包脚本
├── ensp_auto_grader.spec       # PyInstaller 配置
├── core/
│   ├── ssh_client.py           # SSH 多线程采集模块（预留/待接入）
│   └── grader.py               # AI 判分模块（自动启动 llama.cpp）
├── llama_cpp/
│   ├── llama-server.exe        # llama.cpp 服务端
│   └── models/                 # GGUF 模型目录
└── README.md                   # 本文档
```

## 技术栈

| 模块 | 选型 |
|------|------|
| UI 界面 | PySide6 |
| 网络采集 | Netmiko（待接入） |
| AI 评分 | llama.cpp (OpenAI 兼容接口) |
| 打包工具 | PyInstaller |

## 自动启动 AI 服务机制

软件启动时会自动：
1. **检测服务**：检查 `http://127.0.0.1:8080/health`（必要时回退 `/v1/models`）
2. **查找可执行文件**：优先项目目录 `llama_cpp/llama-server.exe`，其次系统 PATH
3. **启动服务**：后台静默启动 `llama-server -m <model.gguf> --host 127.0.0.1 --port 8080`
4. **等待就绪**：轮询接口状态（最多等待约 20 秒）

状态显示示例：
- ✅ AI 服务已运行
- ⏳ 等待 AI 服务启动... (3/20s)
- ✅ AI 服务已就绪

## 注意事项

1. **eNSP 桥接配置**：确保 eNSP 设备已通过 Cloud 桥接到本地网络
2. **文件夹结构**：标准答案和学生答案都需包含 `.topo` 与对应的 `vrpcfg.zip`
3. **模型文件**：请确保 `llama_cpp/models/` 下至少存在一个 `.gguf` 模型文件
4. **服务启动**：若自动启动失败，可手动启动 `llama-server` 后再打开软件

## 许可证

GPLv3 + 商业双授权

默认按 GPLv3 使用；如需商业授权，请另行签署商业许可协议。
