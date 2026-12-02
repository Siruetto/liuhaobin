# Alpha Sprint 补验收用例 —— 报时鸟 DeskBird v0.1.0-alpha.7
# 作者：3124004465 邓家俊（PM / 测试）
# 用法：
#   powershell -ExecutionPolicy Bypass -File acceptance_check.ps1 -StartServer
#   powershell -ExecutionPolicy Bypass -File acceptance_check.ps1 -Base http://127.0.0.1:8765
# 说明：15 条验收用例，覆盖 提醒 / 周期提醒 / 通知导入 / 冲突 / 专注 / 复习卡 /
#       错题 / 薄弱点 / 论文 / 首页与工具数 / 到期事件推送 共 11 个功能面。

param(
    [string]$Base = 'http://127.0.0.1:8788',
    [switch]$StartServer,
    [string]$AppRoot = '',
    [string]$OutJson = ''
)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

# ---------------------------------------------------------------- 工具函数
$script:Cases = New-Object System.Collections.ArrayList
$script:Started = $null

function Write-Case {
    param(
        [string]$Id,
        [string]$Area,
        [string]$Name,
        [bool]$Pass,
        [string]$Expected,
        [string]$Actual,
        [string]$Note = ''
    )
    [void]$script:Cases.Add([pscustomobject]@{
        id       = $Id
        area     = $Area
        name     = $Name
        pass     = $Pass
        expected = $Expected
        actual   = $Actual
        note     = $Note
    })
    $tag = 'PASS'
    if (-not $Pass) { $tag = 'FAIL' }
    Write-Host ("[{0}] {1}  {2} / {3}" -f $tag, $Id, $Area, $Name)
    Write-Host ("        期望：{0}" -f $Expected)
    Write-Host ("        实际：{0}" -f $Actual)
}

function Invoke-Post {
    param([string]$Path, $Body)
    $json = $Body | ConvertTo-Json -Compress -Depth 8
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    Invoke-RestMethod -Method Post -Uri ($Base + $Path) `
        -ContentType 'application/json; charset=utf-8' -Body $bytes -TimeoutSec 10
}

function Invoke-Patch {
    param([string]$Path, $Body)
    $json = $Body | ConvertTo-Json -Compress -Depth 8
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($json)
    Invoke-RestMethod -Method Patch -Uri ($Base + $Path) `
        -ContentType 'application/json; charset=utf-8' -Body $bytes -TimeoutSec 10
}

function Invoke-Get {
    param([string]$Path)
    Invoke-RestMethod -Uri ($Base + $Path) -TimeoutSec 10
}

function Wait-Server {
    param([int]$Attempts = 40)
    for ($i = 0; $i -lt $Attempts; $i++) {
        try {
            $null = Invoke-Get '/api/status'
            return $true
        } catch {
            Start-Sleep -Milliseconds 400
        }
    }
    return $false
}

function Start-App {
    if (-not $AppRoot) {
        $AppRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..\DeskBirdApp') -ErrorAction SilentlyContinue)
        if (-not $AppRoot) { $AppRoot = 'C:\DeskBird\DeskBirdApp' }
    }
    $runDir = Join-Path $env:TEMP ('alpha-accept-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
    New-Item -ItemType Directory -Path $runDir -Force | Out-Null
    $port = ([uri]$Base).Port
    $script:Started = Start-Process python `
        -ArgumentList @(
            (Join-Path $AppRoot 'web_server.py'),
            '--port', "$port",
            '--db', (Join-Path $runDir 'accept.db'),
            '--memory', (Join-Path $runDir 'accept-memory.json')
        ) `
        -WorkingDirectory $AppRoot -WindowStyle Hidden -PassThru
    if (-not (Wait-Server)) { throw "服务未能在 $Base 就绪" }
}

function Stop-App {
    if ($script:Started) {
        Stop-Process -Id $script:Started.Id -Force -ErrorAction SilentlyContinue
        $script:Started = $null
    }
}

# ---------------------------------------------------------------- 执行用例
try {
    if ($StartServer) { Start-App }

    $stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "==== 报时鸟 DeskBird 验收用例执行 ===="
    Write-Host "开始时间：$stamp"
    Write-Host "服务地址：$Base"
    Write-Host ""

    # 用例 01 首页与静态资源
    $page = Invoke-WebRequest -Uri ($Base + '/') -UseBasicParsing -TimeoutSec 10
    $ok = ($page.StatusCode -eq 200) -and ($page.Content -match 'DeskBird')
    Write-Case 'C01' '首页' '首页返回 200 且包含 DeskBird 标识' $ok 'HTTP 200，HTML 含 DeskBird' ("HTTP {0}，长度 {1}" -f $page.StatusCode, $page.Content.Length)

    # 用例 02 版本与工具数
    $status = Invoke-Get '/api/status'
    $ok = ($status.version -eq '0.1.0-alpha.7') -and ([int]$status.tools -eq 10)
    Write-Case 'C02' '首页' '版本号与工具数为 10' $ok 'version=0.1.0-alpha.7，tools=10' ("version={0}，tools={1}，mode={2}" -f $status.version, $status.tools, $status.mode)

    # 用例 03 对话触发工具
    $chat = Invoke-Post '/api/chat' @{ message = '1+1' }
    $ok = ("$($chat.reply)".Trim() -eq '2')
    Write-Case 'C03' '对话' '自然语言“1+1”由工具返回 2' $ok 'reply=2' ("reply={0}，actions={1}" -f $chat.reply, (@($chat.actions).Count))

    # 用例 04 一次性提醒
    $t1 = (Get-Date).Date.AddDays(1).AddHours(9).ToString('yyyy-MM-dd HH:mm')
    $r1 = Invoke-Post '/api/reminders' @{ content = '提交数据库实验报告'; remind_at = $t1; repeat_type = 'once' }
    $pending = @(Invoke-Get '/api/reminders?status=pending' | ForEach-Object { $_.reminders })
    $hit = @($pending | Where-Object { $_.reminder_id -eq $r1.reminder.reminder_id })
    $ok = ($hit.Count -eq 1) -and ($hit[0].repeat_type -eq 'once') -and ($hit[0].remind_at -eq $t1)
    Write-Case 'C04' '提醒' '创建一次性提醒并进入待处理列表' $ok ("1 条 pending，remind_at={0}" -f $t1) ("pending={0}，repeat_type={1}，id={2}" -f @($pending).Count, $hit[0].repeat_type, $r1.reminder.reminder_id)

    # 用例 05 每天重复提醒
    $r2 = Invoke-Post '/api/reminders' @{ content = '每天 21:00 背单词'; remind_at = (Get-Date).Date.AddHours(21).ToString('yyyy-MM-dd HH:mm'); repeat_type = 'daily' }
    $ok = ($r2.reminder.repeat_type -eq 'daily')
    Write-Case 'C05' '周期提醒' '每天重复提醒按 daily 落库' $ok 'repeat_type=daily' ("repeat_type={0}，remind_at={1}" -f $r2.reminder.repeat_type, $r2.reminder.remind_at)

    # 用例 06 固定间隔提醒
    $r3 = Invoke-Post '/api/reminders' @{ content = '每 45 分钟起来喝水'; remind_at = (Get-Date).AddMinutes(45).ToString('yyyy-MM-dd HH:mm'); repeat_type = 'interval'; repeat_interval = 45 }
    $ok = ($r3.reminder.repeat_type -eq 'interval') -and ([int]$r3.reminder.repeat_interval -eq 45)
    Write-Case 'C06' '周期提醒' '固定间隔提醒保留 45 分钟间隔' $ok 'repeat_type=interval，repeat_interval=45' ("repeat_type={0}，interval={1}" -f $r3.reminder.repeat_type, $r3.reminder.repeat_interval)

    # 用例 07 群通知解析
    $noticeText = "今天 22:00 交数据库实验报告；`n明天 09:00 交软件工程文档；`nDDL: 12月5日 23:00 提交课程设计"
    $parsed = Invoke-Post '/api/import/parse' @{ text = $noticeText }
    $items = @($parsed.items)
    $allTimed = (@($items | Where-Object { $_.remind_at -match '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$' }).Count -eq $items.Count)
    $ok = ($items.Count -ge 2) -and $allTimed
    Write-Case 'C07' '通知导入' '一段群通知拆成多条带时间的待确认提醒' $ok 'items>=2 且每条都有 remind_at' ("items={0}，unparsed={1}，时间={2}" -f $items.Count, @($parsed.unparsed).Count, (($items | ForEach-Object { $_.remind_at }) -join ' / '))

    # 用例 08 批量入库
    $committed = Invoke-Post '/api/import/commit' @{ items = $items }
    $created = @($committed.created)
    $ok = ($created.Count -eq $items.Count) -and (@($committed.errors).Count -eq 0)
    Write-Case 'C08' '通知导入' '确认后批量写入提醒库' $ok ("created={0}" -f $items.Count) ("created={0}，errors={1}" -f $created.Count, @($committed.errors).Count)

    # 用例 09 冲突检测
    $conflict = Invoke-Post '/api/conflicts' @{ remind_at = $t1 }
    $hits = @($conflict.conflicts)
    $ok = ($hits.Count -ge 1) -and ($conflict.suggested_time -match '^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$')
    Write-Case 'C09' '冲突' '与已有提醒同刻时给出冲突和顺延建议' $ok 'conflicts>=1 且 suggested_time 非空' ("conflicts={0}（{1}），suggested={2}" -f $hits.Count, (($hits | ForEach-Object { $_.title }) -join ' / '), $conflict.suggested_time)

    # 用例 10 专注计时（开始-打断-继续-结束）
    $focus = Invoke-Post '/api/time/focus/start' @{ title = '复习数据库第三章'; planned_minutes = 25 }
    $fid = $focus.focus.focus_id
    Start-Sleep -Seconds 2
    $paused = Invoke-Post ("/api/time/focus/{0}/pause" -f $fid) @{ reason = '接电话' }
    $resumed = Invoke-Post ("/api/time/focus/{0}/resume" -f $fid) @{}
    Start-Sleep -Seconds 1
    $finished = Invoke-Post ("/api/time/focus/{0}/finish" -f $fid) @{}
    $secs = [int]$finished.focus.accumulated_seconds
    $ok = ($paused.focus.status -eq 'paused') -and ($resumed.focus.status -eq 'running') -and ($finished.focus.status -eq 'completed') -and ($secs -ge 2)
    Write-Case 'C10' '专注' '专注会话记录打断原因并累计有效时长' $ok 'paused→running→completed，累计>=2 秒' ("id={0}，累计={1} 秒，打断次数={2}" -f $fid, $secs, @($finished.focus.interruptions).Count)

    # 用例 11 复习卡
    $note = Invoke-Post '/api/knowledge/notes' @{ title = '数据库范式'; course = '数据库原理'; content = '第一范式要求属性不可再分。第二范式要求非主属性完全依赖候选键。第三范式要求非主属性不传递依赖候选键。' }
    $kb = Invoke-Get '/api/knowledge/overview'
    $cards = @($kb.cards)
    $card = $cards[0]
    $answered = Invoke-Post ("/api/knowledge/cards/{0}/answer" -f $card.card_id) @{ correct = $true }
    $ok = ($cards.Count -ge 1) -and ([int]$answered.card.correct_count -eq 1) -and ([int]$answered.card.interval_days -ge 2)
    Write-Case 'C11' '复习卡' '笔记自动生成复习卡，答对后间隔延长' $ok 'cards>=1，答对后 correct_count=1 且 interval_days>=2' ("cards={0}，card_id={1}，correct_count={2}，interval_days={3}" -f $cards.Count, $card.card_id, $answered.card.correct_count, $answered.card.interval_days)

    # 用例 12 错题本
    $mistake = Invoke-Post '/api/knowledge/mistakes' @{ question = '第三范式要消除什么依赖？'; correct_answer = '非主属性对候选键的传递依赖'; my_answer = '部分依赖'; course = '数据库原理'; topic = '数据库-范式'; explanation = '部分依赖属于第二范式要解决的问题。' }
    $ok = ($mistake.mistake.topic -eq '数据库-范式') -and ($mistake.mistake.status -eq 'open')
    Write-Case 'C12' '错题' '错题按知识点入库并标记为待复习' $ok 'topic=数据库-范式，status=open' ("id={0}，topic={1}，status={2}" -f $mistake.mistake.mistake_id, $mistake.mistake.topic, $mistake.mistake.status)

    # 用例 13 薄弱点
    $wrongAnswer = Invoke-Post ("/api/knowledge/cards/{0}/answer" -f $card.card_id) @{ correct = $false }
    $kb2 = Invoke-Get '/api/knowledge/overview'
    $weak = @($kb2.weak_points)
    $hitWeak = @($weak | Where-Object { $_.topic -eq '数据库-范式' -or $_.topic -eq '数据库范式' })
    $ok = ($hitWeak.Count -ge 1) -and ([int]$hitWeak[0].score -ge 1)
    Write-Case 'C13' '薄弱点' '错题与答错卡片汇入薄弱点排序' $ok 'weak_points 含“数据库-范式”且 score>=1' ("weak_points={0}，命中 score={1}" -f $weak.Count, $hitWeak[0].score)

    # 用例 14 论文题录
    $paper = Invoke-Post '/api/reading/papers' @{ title = 'Attention Is All You Need'; abstract = '本文提出 Transformer，完全基于注意力机制，去掉循环与卷积。编码器和解码器由多头自注意力组成。实验在机器翻译任务上取得更好效果。'; authors = 'Vaswani et al.'; venue = 'NeurIPS'; year = '2017' }
    $moved = Invoke-Post ("/api/reading/papers/{0}/status" -f $paper.paper.paper_id) @{ status = 'reading' }
    $ok = ($paper.paper.status -eq 'queued') -and ($moved.paper.status -eq 'reading') -and ("$($paper.paper.outline)".Length -gt 0)
    Write-Case 'C14' '论文' '论文入库生成阅读提纲并推进状态' $ok 'queued→reading，outline 非空' ("id={0}，status={1}→{2}，outline 长度={3}" -f $paper.paper.paper_id, $paper.paper.status, $moved.paper.status, "$($paper.paper.outline)".Length)

    # 用例 15 到期事件推送
    $demo = Invoke-Post '/api/demo' @{}
    $eventReady = $false
    $eventCount = 0
    for ($i = 0; $i -lt 20; $i++) {
        $events = @((Invoke-Get '/api/events?after=0').events)
        $eventCount = $events.Count
        if ($eventCount -gt 0) { $eventReady = $true; break }
        Start-Sleep -Milliseconds 500
    }
    $ok = $eventReady
    Write-Case 'C15' '提醒推送' '到期提醒写入事件流供前端弹窗播报' $ok 'events>=1' ("events={0}，首条={1}" -f $eventCount, $(if ($eventCount -gt 0) { $events[0].content } else { '无' }))
}
finally {
    Stop-App
}

# ---------------------------------------------------------------- 汇总
$all = @($script:Cases)
$passed = @($all | Where-Object { $_.pass }).Count
$failed = $all.Count - $passed
Write-Host ''
Write-Host '==== 汇总 ===='
Write-Host ("用例总数：{0}，通过：{1}，失败：{2}" -f $all.Count, $passed, $failed)
Write-Host ("结束时间：{0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

$summary = [pscustomobject]@{
    app        = 'DeskBird 报时鸟'
    version    = '0.1.0-alpha.7'
    base       = $Base
    started_at = $stamp
    finished_at = (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')
    total      = $all.Count
    passed     = $passed
    failed     = $failed
    cases      = $all
}
if ($OutJson) {
    $summary | ConvertTo-Json -Depth 6 | Out-File -LiteralPath $OutJson -Encoding UTF8
    Write-Host ("结果已写入：{0}" -f $OutJson)
}
if ($failed -gt 0) { exit 1 }
exit 0
