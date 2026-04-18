#!/usr/bin/env bash
# 本脚本用于交互式选择 LabUtopia 任务配置，并启动主程序（main.py）。
# - 自动检测并列出 config 目录下的 level*.yaml 配置文件。
# - 用户根据序号选择任务后，脚本会以选定的配置名调用 main.py 进行交互运行。

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_CMD="${PYTHON:-python}"
MAIN_PY="$PROJECT_DIR/main.py"
CONFIG_DIR="$PROJECT_DIR/config"

if ! command -v "$PYTHON_CMD" &>/dev/null; then
  echo "错误: 找不到 Python 解释器: $PYTHON_CMD（可先 conda activate labutopia）"
  exit 1
fi

if [[ ! -f "$MAIN_PY" ]]; then
  echo "错误: 找不到 main.py: $MAIN_PY"
  exit 1
fi

if [[ ! -d "$CONFIG_DIR" ]]; then
  echo "错误: 找不到配置目录: $CONFIG_DIR"
  exit 1
fi

mapfile -t CONFIG_FILES < <(ls "$CONFIG_DIR"/level*.yaml 2>/dev/null | sort)
if [[ ${#CONFIG_FILES[@]} -eq 0 ]]; then
  echo "错误: 没有找到任何 level*.yaml 配置文件"
  exit 1
fi

declare -a CONFIG_NAMES=()
for cfg in "${CONFIG_FILES[@]}"; do
  name="$(basename "$cfg" .yaml)"
  CONFIG_NAMES+=("$name")
done

echo "================ LabUtopia 交互启动 ================"
echo "项目目录: $PROJECT_DIR"
echo "Python:    $(command -v "$PYTHON_CMD")"
echo
echo "可选任务列表:"
for i in "${!CONFIG_NAMES[@]}"; do
  printf "  [%2d] %s\n" "$((i + 1))" "${CONFIG_NAMES[$i]}"
done
echo

default_idx=1
read -r -p "请输入任务序号 [默认 $default_idx]: " choice
if [[ -z "${choice:-}" ]]; then
  choice="$default_idx"
fi

if ! [[ "$choice" =~ ^[0-9]+$ ]]; then
  echo "错误: 请输入数字序号"
  exit 1
fi

if (( choice < 1 || choice > ${#CONFIG_NAMES[@]} )); then
  echo "错误: 序号超出范围 (1-${#CONFIG_NAMES[@]})"
  exit 1
fi

config_name="${CONFIG_NAMES[$((choice - 1))]}"

echo
echo "--------------- 运行配置 ---------------"
echo "config-name : $config_name"
echo "等价命令    : $PYTHON_CMD main.py --config-name $config_name"
echo "----------------------------------------"
echo

read -r -p "确认启动? [Y/n]: " confirm
if [[ -n "${confirm:-}" && "${confirm,,}" != "y" && "${confirm,,}" != "yes" ]]; then
  echo "已取消。"
  exit 0
fi

cd "$PROJECT_DIR"
cmd=("$PYTHON_CMD" "$MAIN_PY" "--config-name" "$config_name")

echo
echo "执行命令:"
printf '  %q' "${cmd[@]}"
echo
echo
"${cmd[@]}"
