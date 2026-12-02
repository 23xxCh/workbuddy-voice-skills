#!/usr/bin/env bash
# WorkBuddy 语音 Skill 安装器（macOS / Linux / Git Bash）
# 一行安装（全部）：
#   curl -fsSL https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.sh | bash -s -- --all
# 一行安装（指定）：
#   curl -fsSL https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.sh | bash -s -- doubao-voice rime-audio
# 也可下载后运行：bash install.sh --list
# 只需 curl + tar，无需 git。

set -euo pipefail

REPO="23xxCh/workbuddy-voice-skills"
BRANCH="${WB_SKILLS_BRANCH:-master}"
TARBALL="https://codeload.github.com/${REPO}/tar.gz/refs/heads/${BRANCH}"
SKILLS_DIR="${WORKBUDDY_SKILLS_DIR:-${HOME}/.workbuddy/skills}"
FORCE=0
SKILLS=(
  bailian-audio deepseek-audio doubao-voice elevenlabs-audio mimo-audio
  minimax-audio moss-audio rime-audio stepfun-audio unisound-audio xunfei-speech
)

usage() {
  cat <<'EOF'
用法: install.sh [选项] [skill名 ...]

选项:
  --all          安装全部 11 个语音 skill
  --list         列出所有可安装的 skill
  --dir DIR      指定安装目录（默认 ~/.workbuddy/skills）
  --force        覆盖已存在的 skill（会保留已有 config.json 里的 Key）
  -h, --help     显示帮助

不传 skill 名时会打印用法。也可用环境变量 WORKBUDDY_SKILLS_DIR / WB_SKILLS_BRANCH。
EOF
}

list_skills() {
  echo "可安装的 skill:"
  for s in "${SKILLS[@]}"; do echo "  - $s"; done
}

is_valid_skill() {
  local name="$1" s
  for s in "${SKILLS[@]}"; do [ "$s" = "$name" ] && return 0; done
  return 1
}

# 下载整个仓库并解压，回显解压后的根目录路径
download_repo() {
  local tmp="$1"
  local archive="${tmp}/repo.tar.gz"
  echo "↓ 下载 skill 仓库 ..." >&2
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$TARBALL" -o "$archive" || return 1
  elif command -v wget >/dev/null 2>&1; then
    wget -q "$TARBALL" -O "$archive" || return 1
  else
    echo "错误: 需要 curl 或 wget" >&2
    return 1
  fi
  tar -xzf "$archive" -C "$tmp" || return 1
  # codeload 解压目录形如 workbuddy-voice-skills-master
  local root
  root="$(find "$tmp" -maxdepth 1 -type d -name 'workbuddy-voice-skills-*' | head -1)"
  [ -n "$root" ] || return 1
  echo "$root"
}

# ---- 解析参数 ----
SELECTED=()
while [ $# -gt 0 ]; do
  case "$1" in
    --all) for s in "${SKILLS[@]}"; do SELECTED+=("$s"); done; shift ;;
    --list) list_skills; exit 0 ;;
    --dir) SKILLS_DIR="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "未知选项: $1" >&2; usage; exit 1 ;;
    *) SELECTED+=("$1"); shift ;;
  esac
done

if [ ${#SELECTED[@]} -eq 0 ]; then
  usage; echo ""; list_skills; exit 0
fi

echo "安装目录: $SKILLS_DIR"
mkdir -p "$SKILLS_DIR"

tmp="$(mktemp -d 2>/dev/null || echo "${TMPDIR:-/tmp}/wb-skill-$$")"
trap 'rm -rf "$tmp"' EXIT
repo_root="$(download_repo "$tmp")" || { echo "✗ 下载仓库失败，检查网络或 WB_SKILLS_BRANCH" >&2; exit 1; }

fail=0
for skill in "${SELECTED[@]}"; do
  if ! is_valid_skill "$skill"; then
    echo "✗ 未知 skill: $skill（用 --list 查看）"; fail=1; continue
  fi
  src="${repo_root}/${skill}"
  if [ ! -d "$src" ]; then
    echo "✗ 仓库中找不到 $skill"; fail=1; continue
  fi
  dest="${SKILLS_DIR}/${skill}"
  if [ -d "$dest" ] && [ "$FORCE" -eq 0 ]; then
    echo "• $skill 已存在，跳过（加 --force 覆盖）"; continue
  fi
  # 覆盖前保留用户已有的 config.json（含真实 Key）
  if [ -d "$dest" ] && [ -f "$dest/scripts/config.json" ]; then
    cp "$dest/scripts/config.json" "${tmp}/${skill}.config.json"
  fi
  [ -d "$dest" ] && rm -rf "$dest"
  cp -R "$src" "$dest"
  if [ -f "${tmp}/${skill}.config.json" ]; then
    cp "${tmp}/${skill}.config.json" "$dest/scripts/config.json"
    echo "  (已保留你原来的 config.json)"
  fi
  echo "✓ $skill 安装完成 -> $dest"
done

echo ""
if [ "$fail" -eq 0 ]; then
  echo "完成！给每个 skill 的 scripts/config.example.json 复制为 config.json 并填入 Key，然后重启 Agent。"
else
  echo "部分 skill 安装失败，请检查上面的错误。"; exit 1
fi
