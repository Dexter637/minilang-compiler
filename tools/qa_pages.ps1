# Per-page content summary: detects pages that are almost empty (bad pagination).
$ErrorActionPreference = "Stop"
$candidates = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "..") -Filter "*.docx" |
    Where-Object { $_.Name -notlike "~*" }
$Path = $candidates[0].FullName

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $word.Documents.Open($Path, $false, $true)
try {
    $pages = $doc.ComputeStatistics(2)
    $stats = @{}
    for ($p = 1; $p -le $pages; $p++) {
        $stats[$p] = [pscustomobject]@{ chars = 0; paras = 0; tables = 0; shapes = 0; first = ""; last = "" }
    }

    for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
        $para = $doc.Paragraphs.Item($i)
        $page = $para.Range.Information(3)
        if (-not $stats.ContainsKey($page)) { continue }
        $text = $para.Range.Text.Trim()
        $stats[$page].chars += $text.Length
        $stats[$page].paras += 1
        if ($stats[$page].first -eq "" -and $text.Length -gt 0) { $stats[$page].first = $text }
        if ($text.Length -gt 0) { $stats[$page].last = $text }
    }
    for ($i = 1; $i -le $doc.Tables.Count; $i++) {
        $page = $doc.Tables.Item($i).Range.Information(3)
        if ($stats.ContainsKey($page)) { $stats[$page].tables += 1 }
    }
    for ($i = 1; $i -le $doc.InlineShapes.Count; $i++) {
        $page = $doc.InlineShapes.Item($i).Range.Information(3)
        if ($stats.ContainsKey($page)) { $stats[$page].shapes += 1 }
    }

    foreach ($p in ($stats.Keys | Sort-Object)) {
        $s = $stats[$p]
        $first = $s.first
        if ($first.Length -gt 28) { $first = $first.Substring(0, 28) }
        $last = $s.last
        if ($last.Length -gt 28) { $last = $last.Substring(0, 28) }
        $flag = if ($s.chars -lt 150 -and $s.tables -eq 0 -and $s.shapes -eq 0) { "  <== SPARSE" } else { "" }
        Write-Output ("page {0,2}: chars={1,4} paras={2,3} tables={3} shapes={4} | {5} ... {6}{7}" -f `
            $p, $s.chars, $s.paras, $s.tables, $s.shapes, $first, $last, $flag)
    }
}
finally {
    $doc.Close([ref]$false)
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    [GC]::Collect()
}