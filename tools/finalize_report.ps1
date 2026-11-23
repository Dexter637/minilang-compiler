# Finalize the report with Word: tighten the TOC styles, refresh fields/TOC, and
# repaginate until the TOC page numbers match the real layout.
$ErrorActionPreference = "Stop"
$candidates = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "..") -Filter "*.docx" |
    Where-Object { $_.Name -notlike "~*" }
$Path = $candidates[0].FullName

$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
$doc = $word.Documents.Open($Path, $false, $false)
try {
    # 1. TOC paragraph styles: single spacing, no space before/after
    foreach ($style in $doc.Styles) {
        if ($style.Type -ne 1) { continue }
        $name = $style.NameLocal
        if ($name -like "TOC ?" ) {
            $style.ParagraphFormat.LineSpacingRule = 0   # wdLineSpaceSingle
            $style.ParagraphFormat.SpaceBefore = 0
            $style.ParagraphFormat.SpaceAfter = 0
        }
    }

    # 2. headings keep with the following paragraph, figures keep with captions
    foreach ($styleId in @(-2, -3, -4)) {
        $doc.Styles.Item($styleId).ParagraphFormat.KeepWithNext = $true
        $doc.Styles.Item($styleId).ParagraphFormat.KeepTogether = $true
    }
    for ($i = 1; $i -le $doc.InlineShapes.Count; $i++) {
        $para = $doc.InlineShapes.Item($i).Range.Paragraphs.Item(1)
        $para.Format.KeepWithNext = $true
        $para.Format.KeepTogether = $true
    }

    # 3. refresh every field, then the TOC; repaginate and refresh once more so
    #    the cached page numbers reflect the final layout
    $doc.Fields.Update() | Out-Null
    for ($pass = 1; $pass -le 2; $pass++) {
        for ($i = 1; $i -le $doc.TablesOfContents.Count; $i++) {
            $doc.TablesOfContents.Item($i).Update() | Out-Null
        }
        $doc.Repaginate()
    }

    Write-Output ("pages: " + $doc.ComputeStatistics(2))
    for ($i = 1; $i -le $doc.TablesOfContents.Count; $i++) {
        Write-Output "---- TOC ----"
        Write-Output $doc.TablesOfContents.Item($i).Range.Text
    }

    $doc.Save()
    Write-Output "saved"
}
finally {
    if ($doc -ne $null) { $doc.Close([ref]$false) }
    if ($word -ne $null) { $word.Quit() }
    if ($word -ne $null) { [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null }
    [GC]::Collect()
}