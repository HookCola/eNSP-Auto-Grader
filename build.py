"""
一键打包脚本

使用方法:
    python build.py

可选参数:
    --clean                清理旧的构建文件
    --no-upx               禁用 UPX 压缩
    --target               目标平台 (win|linux|mac)，默认 win
    --yes                  发现问题时仍继续打包（非交互）
    --non-interactive      非交互模式；发现问题立即中止
"""
import os
import sys
import subprocess
import shutil
from pathlib import Path


SUPPORTED_TARGETS = {"win", "linux", "mac"}


def parse_target() -> str:
    target = "win"
    args = sys.argv[1:]
    for i, arg in enumerate(args):
        if arg == "--target" and i + 1 < len(args):
            target = args[i + 1].strip().lower()
            break
        if arg.startswith("--target="):
            target = arg.split("=", 1)[1].strip().lower()
            break

    if target not in SUPPORTED_TARGETS:
        print(f"ERROR: 不支持的目标平台: {target}")
        print("       可选值: win, linux, mac")
        sys.exit(1)

    return target


def pyinstaller_cmd() -> list[str]:
    return [sys.executable, "-m", "PyInstaller"]
def has_flag(flag: str) -> bool:
    return flag in sys.argv


def clean_build():
    """清理旧的构建文件"""
    print("[CLEAN] 清理旧的构建文件...")

    dirs_to_remove = ["build", "dist"]
    for dir_name in dirs_to_remove:
        path = Path(dir_name)
        if path.exists():
            shutil.rmtree(path)
            print(f"  OK 已删除 {dir_name}/")

    print()


def platform_runtime_patterns(target: str):
    if target == "win":
        return ["llama-server.exe", "*.dll"]
    if target == "linux":
        return ["llama-server", "*.so", "*.so.*"]
    return ["llama-server", "*.dylib"]


def check_runtime_files(target: str):
    runtime_dir = Path("llama_cpp")
    if not runtime_dir.exists():
        print("WARN: llama_cpp/ 目录不存在（将打包不含 llama.cpp 运行时的版本）")
        return

    matched_files = []
    for pattern in platform_runtime_patterns(target):
        matched_files.extend(runtime_dir.glob(pattern))

    matched_files = [p for p in matched_files if p.is_file()]

    if not matched_files:
        print(f"WARN: 未找到目标平台({target})运行时文件（可继续打包外部服务模式）")
        return

    total_size = sum(f.stat().st_size for f in matched_files)
    print(f"OK: 检测到目标平台({target})运行时文件 {len(matched_files)} 个 ({total_size / 1024 / 1024:.1f} MB)")

    if target == "win":
        mtmd_path = runtime_dir / "mtmd.dll"
        if mtmd_path.exists():
            print("OK: 检测到 mtmd.dll")
        else:
            print("WARN: 未检测到 mtmd.dll（运行 llama-server.exe 可能失败）")


def check_prerequisites(target: str):
    """检查打包前提条件"""
    print("[CHECK] 检查打包前提条件...")
    print(f"[TARGET] {target}")

    issues = []

    if not Path("main.py").exists():
        issues.append("ERROR: 主程序 main.py 不存在")
    else:
        print("  OK main.py 存在")

    if not Path("core").exists():
        issues.append("ERROR: core/ 目录不存在")
    else:
        print("  OK core/ 目录存在")

        required_core_files = ["_init_.py", "ssh_client.py", "grader.py"]
        for file_name in required_core_files:
            file_path = Path(f"core/{file_name}")
            if not file_path.exists():
                issues.append(f"ERROR: {file_path.as_posix()} 不存在")
            else:
                print(f"  OK {file_path.as_posix()} 存在")

    check_runtime_files(target)

    models_path = Path("llama_cpp/models")
    if not models_path.exists() or not list(models_path.iterdir()):
        print("WARN: llama_cpp/models/ 目录为空（将打包不含模型的版本）")
    else:
        total_size = sum(f.stat().st_size for f in models_path.rglob("*") if f.is_file())
        print(f"OK: llama_cpp/models/ 存在 ({total_size / 1024 / 1024:.1f} MB)")

    if not Path("resources").exists():
        issues.append("ERROR: resources/ 目录不存在")
    else:
        print("  OK resources/ 目录存在")

    try:
        subprocess.run(pyinstaller_cmd() + ["--version"], capture_output=True, check=True)
        print("  OK PyInstaller 已安装")
    except Exception:
        issues.append(f"ERROR: PyInstaller 未安装到当前解释器: {sys.executable}")
        issues.append(f"       请运行: {sys.executable} -m pip install pyinstaller")

    print()

    if issues:
        print("[ISSUES] 发现以下问题：")
        for issue in issues:
            print(f"  {issue}")
        print()

        assume_yes = has_flag("--yes")
        non_interactive = has_flag("--non-interactive")

        if assume_yes:
            print("[WARN] 已指定 --yes，忽略以上问题并继续打包")
            return

        if non_interactive or not sys.stdin.isatty():
            print("[ERROR] 当前为非交互模式且存在问题，已中止（可使用 --yes 强制继续）")
            sys.exit(1)

        try:
            response = input("是否继续打包？(y/n): ")
        except EOFError:
            print("[ERROR] 读取输入失败，已中止（可使用 --yes 强制继续）")
            sys.exit(1)

        if response.lower() != "y":
            sys.exit(1)

    print("[CHECK] 前提条件检查完成")
    print()


def build(target: str):
    """执行打包"""
    print("[BUILD] 开始打包...")
    print()

    cmd = pyinstaller_cmd() + ["ensp_auto_grader.spec"]
    use_upx = "--no-upx" not in sys.argv

    if not use_upx:
        cmd.append("--no-upx")
        print("INFO: 已禁用 UPX 压缩")

    print(f"执行命令: {' '.join(cmd)}")
    print()

    try:
        env = os.environ.copy()
        env["ENSP_BUILD_TARGET"] = target
        subprocess.run(cmd, check=True, env=env)

        print("[BUILD] 打包成功")
        print()

        output_dir = Path("dist/ensp_auto_grader")
        if output_dir.exists():
            total_size = sum(f.stat().st_size for f in output_dir.rglob("*") if f.is_file())
            print(f"输出目录: {output_dir.absolute()}")
            print(f"总大小: {total_size / 1024 / 1024:.1f} MB")
            print()

            app_name = "ensp_auto_grader.exe" if target == "win" else "ensp_auto_grader"
            app_file = output_dir / app_name
            if app_file.exists():
                print(f"APP: {app_file.name} ({app_file.stat().st_size / 1024 / 1024:.1f} MB)")

            server_name = "llama-server.exe" if target == "win" else "llama-server"
            server_file = output_dir / "llama_cpp" / server_name
            if server_file.exists():
                print(f"RUNTIME: {server_name} ({server_file.stat().st_size / 1024 / 1024:.1f} MB)")

            models_dir = output_dir / "llama_cpp" / "models"
            if models_dir.exists():
                models_size = sum(f.stat().st_size for f in models_dir.rglob("*") if f.is_file())
                print(f"MODELS: llama_cpp/models/ ({models_size / 1024 / 1024:.1f} MB)")

        run_file = "dist/ensp_auto_grader/ensp_auto_grader.exe" if target == "win" else "dist/ensp_auto_grader/ensp_auto_grader"
        print()
        print(f"[DONE] 可以运行 {run_file}")

    except subprocess.CalledProcessError as e:
        print()
        print("[ERROR] 打包失败")
        print(f"错误代码: {e.returncode}")
        sys.exit(1)


def main():
    target = parse_target()

    print("=" * 60)
    print("eNSP 自动评分工具 - 一键打包脚本")
    print("=" * 60)
    print()

    if "--clean" in sys.argv:
        clean_build()

    check_prerequisites(target)
    build(target)

    print()
    print("=" * 60)


if __name__ == "__main__":
    main()
