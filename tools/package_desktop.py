"""只从本次构建的目录制包，绝不压入旧的 data、存档或调试日志。"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "CET6Coach-portable"


def main():
    subprocess.run(["npm.cmd", "--prefix", "frontend", "run", "build"], cwd=ROOT, check=True)
    build = ROOT / "build"
    target = ROOT / "dist/v3"
    build.mkdir(exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=build) as work:
        subprocess.run([sys.executable, "-m", "PyInstaller", "--workpath", work + "/work",
                        "--distpath", work + "/out", "CET6Coach_portable.spec"], cwd=ROOT, check=True)
        package = Path(work) / "out" / NAME
        for item in ["README.md", "LICENSE", "THIRD_PARTY.md", "CHANGELOG.md"]:
            shutil.copyfile(ROOT / item, package / item)
        shutil.copyfile(ROOT / "frontend/node_modules/vue/LICENSE", package / "Vue-LICENSE.txt")
        if any(p.name in ("data", "progress.json") or p.suffix == ".log" for p in package.rglob("*")):
            raise RuntimeError("构建目录中发现非发布文件，已停止。")
        archive = shutil.make_archive(str(Path(work) / NAME), "zip", package.parent, NAME)
        output = target / "CET6Coach-v3.0.0-windows-x64.zip"
        Path(archive).replace(output)
        print(output)


if __name__ == "__main__":
    main()
