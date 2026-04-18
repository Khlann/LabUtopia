#!/usr/bin/env bash
# 依次运行 config/ 下每个 level*.yaml 任务，每个任务只采集 1 条 episode（需已激活含 Isaac 的 Python 环境）。
# 用法:
#   conda activate labutopia
#   ./scripts/collect_one_episode_all_tasks.sh
# 可选环境变量:
#   PYTHON=python3          指定解释器
#   EXTRA_MAIN_ARGS="..."   追加传给 main.py 的参数，例如: EXTRA_MAIN_ARGS="--no-video"
#   FAIL_FAST=1             任一任务失败则立即退出

set -uo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_CMD="${PYTHON:-python}"
CONFIG_DIR="$PROJECT_DIR/config"
MAIN_PY="$PROJECT_DIR/main.py"

if ! command -v "$PYTHON_CMD" &>/dev/null; then
  echo "错误: 找不到 $PYTHON_CMD"
  exit 1
fi

if [[ ! -f "$MAIN_PY" ]]; then
  echo "错误: 找不到 $MAIN_PY"
  exit 1
fi

mapfile -t CONFIG_FILES < <(ls "$CONFIG_DIR"/level*.yaml 2>/dev/null | sort)
if [[ ${#CONFIG_FILES[@]} -eq 0 ]]; then
  echo "错误: $CONFIG_DIR 下没有 level*.yaml"
  exit 1
fi

failed=()
cd "$PROJECT_DIR"

for cfg in "${CONFIG_FILES[@]}"; do
  name="$(basename "$cfg" .yaml)"
  echo ""
  echo "========== 开始: $name (max_episodes=1) =========="
  # shellcheck disable=SC2086
  if ! $PYTHON_CMD "$MAIN_PY" --config-name "$name" --max-episodes 1 ${EXTRA_MAIN_ARGS:-}; then
    failed+=("$name")
    if [[ "${FAIL_FAST:-}" == "1" ]]; then
      echo "FAIL_FAST=1，退出。"
      exit 1
    fi
  fi
done

echo ""
if [[ ${#failed[@]} -gt 0 ]]; then
  echo "以下任务运行失败 (${#failed[@]}): ${failed[*]}"
  exit 1
fi
echo "全部任务已各跑 1 条数据，完成。"
