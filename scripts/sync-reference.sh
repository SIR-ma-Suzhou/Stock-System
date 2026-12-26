#!/usr/bin/env bash
# 同步 5 个第三方参考仓库到 Reference-Items/ 原位置（规则见 CLAUDE.md）
# 用法: bash scripts/sync-reference.sh [depth]    # depth 默认 1（浅克隆）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="$ROOT/Reference-Items"
LIST="$ROOT/scripts/reference-repos.list"
DEPTH="${1:-1}"

[ -f "$LIST" ] || { echo "清单不存在: $LIST"; exit 1; }
mkdir -p "$DEST"

while IFS=$'\t' read -r url dir branch; do
  # 跳过空行与注释行
  [[ -z "$url" || "$url" == \#* ]] && continue
  [ -n "$dir" ] || { echo "清单行格式错误（缺少目录名）: $url"; exit 1; }

  target="$DEST/$dir"
  if [ -d "$target/.git" ]; then
    # 未指定分支时沿用本地当前分支
    branch="${branch:-$(git -C "$target" rev-parse --abbrev-ref HEAD)}"
    echo "==> 更新 $dir (分支 $branch)"
    git -C "$target" fetch --depth "$DEPTH" origin "$branch"
    git -C "$target" reset --hard "origin/$branch"
  else
    echo "==> 首次克隆 $url -> $dir (分支 ${branch:-默认})"
    rm -rf "$target"
    if [ -n "$branch" ]; then
      git clone --depth "$DEPTH" --branch "$branch" "$url" "$target"
    else
      git clone --depth "$DEPTH" "$url" "$target"
    fi
  fi
done < "$LIST"

echo "完成：第三方仓库已同步到 $DEST"
