# Final verification in a fresh Word session:
#  - page count and front-matter pages
#  - every TOC entry's cached page number against the real heading page
#  - image sizes and count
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
    Write-Output ("pages: " + $pages)

    # first body heading absolute page -> number of front-matter pages
    $firstBodyPage = $null
    for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
        $p = $doc.Paragraphs.Item($i)
        if ($p.Style.NameLocal -eq "标题 1" -and $p.Range.Text.Trim() -ne "") {
            $firstBodyPage = $p.Range.Information(3)
            break
        }
    }
    $front = $firstBodyPage - 1
    Write-Output ("front matter pages: " + $front)

    # heading page map (section-relative page = absolute - front)
    $headingPages = @{}
    for ($i = 1; $i -le $doc.Paragraphs.Count; $i++) {
        $p = $doc.Paragraphs.Item($i)
        $style = $p.Style.NameLocal
        if (($style -eq "标题 1" -or $style -eq "标题 2") -and $p.Range.Text.Trim() -ne "") {
            $text = $p.Range.Text.Trim()
            $headingPages[$text] = $p.Range.Information(3) - $front
        }
    }

    # parse TOC text: "title<tab>page"
    $tocText = $doc.TablesOfContents.Item(1).Range.Text
    $mismatch = 0
    $checked = 0
    foreach ($line in ($tocText -split "`r")) {
        if ($line.Trim() -eq "") { continue }
        $parts = $line -split "`t"
        if ($parts.Count -lt 2) { continue }
        $title = $parts[0].Trim()
        $page = 0
        if (-not [int]::TryParse($parts[$parts.Count - 1].Trim(), [ref]$page)) { continue }
        $checked++
        if (-not $headingPages.ContainsKey($title)) {
            Write-Output ("  TOC entry without heading: " + $title)
            $mismatch++
            continue
        }
        if ($headingPages[$title] -ne $page) {
            Write-Output ("  MISMATCH: " + $title + " toc=" + $page + " actual=" + $headingPages[$title])
            $mismatch++
        }
    }
    Write-Output ("TOC entries checked: " + $checked + ", mismatches: " + $mismatch)

    Write-Output ("inline shapes: " + $doc.InlineShapes.Count)
    for ($i = 1; $i -le $doc.InlineShapes.Count; $i++) {
        $shape = $doc.InlineShapes.Item($i)
        Write-Output ("  shape " + $i + ": " + [math]::Round($shape.Width / 28.3464567, 2) + " x " +
            [math]::Round($shape.Height / 28.3464567, 2) + " cm on page " + $shape.Range.Information(3))
    }
    Write-Output ("tables: " + $doc.Tables.Count)
    Write-Output ("sections: " + $doc.Sections.Count)
    Write-Output ("words: " + $doc.ComputeStatistics(0) + ", characters: " + $doc.ComputeStatistics(3))
}
finally {
    $doc.Close([ref]$false)
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
    [GC]::Collect()
}