# 用 Word COM 更新四份阶段报告的目录域并导出 PDF。
# 用法：powershell -ExecutionPolicy Bypass -File docs\export_stage_pdf.ps1
$ErrorActionPreference = "Stop"
$docs = @(
    "编译原理阶段报告-阶段一-表达式求值引擎-刘澎.docx",
    "编译原理阶段报告-阶段二-优化与等价性证明-刘澎.docx",
    "编译原理阶段报告-阶段三-控制流与大步语义-刘澎.docx",
    "编译原理阶段报告-阶段四-代码生成与编译正确性-刘澎.docx"
)
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    foreach ($name in $docs) {
        $docx = Join-Path $dir $name
        $pdf = [System.IO.Path]::ChangeExtension($docx, ".pdf")
        Write-Host "processing $name"
        $doc = $word.Documents.Open($docx, $false, $false)
        foreach ($toc in $doc.TablesOfContents) {
            $toc.Update() | Out-Null
        }
        $doc.Fields.Update() | Out-Null
        $doc.Save()
        # ExportAsFixedFormat: 17 = wdExportFormatPDF
        $doc.ExportAsFixedFormat($pdf, 17)
        $doc.Close($false)
        Write-Host "  -> $pdf"
    }
} finally {
    $word.Quit()
    [System.Runtime.InteropServices.Marshal]::ReleaseComObject($word) | Out-Null
}
Write-Host "all PDFs exported"
