# WorkBuddy 语音 Skill 安装器（Windows PowerShell）
# 一行安装（全部）:
#   irm https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.ps1 | iex
# 一行安装（指定，先设环境变量）:
#   $env:WB_SKILLS="doubao-voice,rime-audio"; irm https://raw.githubusercontent.com/23xxCh/workbuddy-voice-skills/master/install.ps1 | iex
# 或下载后运行:
#   .\install.ps1 -All
#   .\install.ps1 doubao-voice
#   .\install.ps1 -List
# 只需 PowerShell，无需 git。

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Skills,
    [switch]$All,
    [switch]$List,
    [switch]$Force,
    [string]$Dir
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = "23xxCh/workbuddy-voice-skills"
$Branch = if ($env:WB_SKILLS_BRANCH) { $env:WB_SKILLS_BRANCH } else { "master" }
$Tarball = "https://codeload.github.com/$Repo/tar.gz/refs/heads/$Branch"
$SkillsDir = if ($Dir) { $Dir } elseif ($env:WORKBUDDY_SKILLS_DIR) { $env:WORKBUDDY_SKILLS_DIR } else { Join-Path $HOME ".workbuddy\skills" }
$ForceFlag = $Force -or ($env:WB_FORCE -eq "1")

$AllSkills = @(
    "bailian-audio","deepseek-audio","doubao-voice","elevenlabs-audio","mimo-audio",
    "minimax-audio","moss-audio","rime-audio","stepfun-audio","unisound-audio","xunfei-speech"
)

function Show-Usage {
    Write-Host @"
用法: install.ps1 [选项] [skill名 ...]

选项:
  -All          安装全部 11 个语音 skill
  -List         列出所有可安装的 skill
  -Dir DIR      指定安装目录（默认 ~/.workbuddy/skills）
  -Force        覆盖已存在的 skill（会保留已有 config.json 里的 Key）

一行执行时用环境变量传参:
  `$env:WB_SKILLS="doubao-voice,rime-audio"; irm <url>/install.ps1 | iex
  `$env:WB_SKILLS="all"; irm <url>/install.ps1 | iex
  `$env:WORKBUDDY_SKILLS_DIR="D:\my\skills"; ...
"@
}

if ($List) {
    Write-Host "可安装的 skill:"
    $AllSkills | ForEach-Object { Write-Host "  - $_" }
    return
}

# 合并位置参数 + 环境变量 WB_SKILLS
$selected = @()
if ($Skills) { $selected += $Skills }
if ($env:WB_SKILLS) {
    foreach ($x in ($env:WB_SKILLS -split ",")) {
        $x = $x.Trim()
        if ($x -ieq "all") { $All = $true } elseif ($x) { $selected += $x }
    }
}
if ($All) { $selected = @($AllSkills) }

if ($selected.Count -eq 0) {
    Show-Usage
    Write-Host ""
    Write-Host "可安装的 skill:"
    $AllSkills | ForEach-Object { Write-Host "  - $_" }
    return
}

Write-Host "安装目录: $SkillsDir"
New-Item -ItemType Directory -Force -Path $SkillsDir | Out-Null

$tmp = Join-Path ([IO.Path]::GetTempPath()) ("wb-skills-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
try {
    $archive = Join-Path $tmp "repo.tar.gz"
    Write-Host "↓ 下载 skill 仓库 ..."
    Invoke-WebRequest -Uri $Tarball -OutFile $archive -UseBasicParsing
    tar -xzf $archive -C $tmp
    if ($LASTEXITCODE -ne 0) { throw "解压失败" }
    $repoRoot = Get-ChildItem -Path $tmp -Directory -Filter "workbuddy-voice-skills-*" | Select-Object -First 1
    if (-not $repoRoot) { throw "找不到解压后的仓库目录" }

    $fail = 0
    foreach ($skill in $selected) {
        if ($AllSkills -notcontains $skill) {
            Write-Host "✗ 未知 skill: $skill（用 -List 查看）"
            $fail = 1; continue
        }
        $src = Join-Path $repoRoot.FullName $skill
        if (-not (Test-Path $src)) {
            Write-Host "✗ 仓库中找不到 $skill"
            $fail = 1; continue
        }
        $dest = Join-Path $SkillsDir $skill
        if ((Test-Path $dest) -and (-not $ForceFlag)) {
            Write-Host "• $skill 已存在，跳过（加 -Force 覆盖）"
            continue
        }
        # 覆盖前保留用户已有的 config.json
        $keepCfg = Join-Path $tmp "$skill.config.json"
        $oldCfg = Join-Path $dest "scripts\config.json"
        if ((Test-Path $dest) -and (Test-Path $oldCfg)) {
            Copy-Item $oldCfg $keepCfg -Force
        }
        if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
        Copy-Item $src $dest -Recurse -Force
        if (Test-Path $keepCfg) {
            New-Item -ItemType Directory -Force -Path (Join-Path $dest "scripts") | Out-Null
            Copy-Item $keepCfg (Join-Path $dest "scripts\config.json") -Force
            Write-Host "  (已保留你原来的 config.json)"
        }
        Write-Host "✓ $skill 安装完成 -> $dest"
    }

    Write-Host ""
    if ($fail -eq 0) {
        Write-Host "完成！给每个 skill 的 scripts/config.example.json 复制为 config.json 并填入 Key，然后重启 Agent。"
    } else {
        Write-Host "部分 skill 安装失败，请检查上面的错误。"
        exit 1
    }
} finally {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
