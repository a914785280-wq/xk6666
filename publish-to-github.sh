#!/usr/bin/env bash
# 一键发布到 GitHub（供下载学习）
# 前置：本机已安装 gh 且已登录（gh auth login），或有 GH_TOKEN 环境变量
# 用法：./publish-to-github.sh [仓库名]  默认 xiaoai-voice-director
set -euo pipefail

REPO="${1:-xiaoai-voice-director}"
OWNER="$(gh api user --jq .login)"
echo "发布到 GitHub：${OWNER}/${REPO}"

# 1. 若仓库不存在则创建公开仓库
if gh repo view "${OWNER}/${REPO}" >/dev/null 2>&1; then
  echo "仓库已存在，直接推送"
else
  echo "创建公开仓库 ${REPO} ..."
  gh repo create "${REPO}" --public --description "小爱语音联动电视播放 Voice Director v16 - 语音识别→语义解析→版本硬约束→自动选源→VLC连播" --source=. --remote=origin --push
  echo "✅ 发布完成：https://github.com/${OWNER}/${REPO}"
  exit 0
fi

# 2. 仓库已存在：初始化本地 git 并强推 main
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"
git init -q
git add -A
git -c user.name="voice-director" -c user.email="voice-director@users.noreply.github.com" commit -qm "Release v16: 通用语义解析 + 版本硬约束 + 回归测试" || true
git branch -M main
if git remote get-url origin >/dev/null 2>&1; then
  git remote set-url origin "https://github.com/${OWNER}/${REPO}.git"
else
  git remote add origin "https://github.com/${OWNER}/${REPO}.git"
fi
git push -f origin main
echo "✅ 发布完成：https://github.com/${OWNER}/${REPO}"
