$ErrorActionPreference='Stop'
$w=New-Object -ComObject Word.Application
try {
$w.Visible=$false
$w.DisplayAlerts=0
$d=$w.Documents.Open((Join-Path $PWD 'AUV_R4_终版.docx'),$false,$false,$false)
$d.Repaginate()
foreach($toc in $d.TablesOfContents){$toc.Update()
$fmt=$toc.Range.ParagraphFormat
$fmt.SpaceBefore=0
$fmt.SpaceAfter=0
$fmt.LineSpacingRule=4
$fmt.LineSpacing=19
$fmt.DisableLineHeightGrid=-1
$toc.Range.Font.Size=10.5
}
$d.Repaginate()
foreach($toc in $d.TablesOfContents){$toc.UpdatePageNumbers()}
$d.Save()
$d.ExportAsFixedFormat((Join-Path $PWD 'AUV_R4_终版.pdf'),17)
$d.Close(0)
}finally{$w.Quit(0)}
