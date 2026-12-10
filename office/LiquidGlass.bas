Attribute VB_Name = "LiquidGlass"
Option Explicit

Private Const APPNAME As String = "PptLiquidGlass"
Private Const SECTION As String = "Config"
Private Const OWNER As String = "LG_OWNER"
Private Const MODE As String = "LG_MODE"
Private Const PRESETKEY As String = "LG_PRESET"
Private Const FILLKEY As String = "LG_ORIGINAL_FILL_VISIBLE"
Private Const LINEKEY As String = "LG_ORIGINAL_LINE_VISIBLE"
Private Const MATOPT As String = "LG_MATERIAL_OPTIONS"

Public Sub LGClear(control As IRibbonControl)
    ApplyGlass "clear", False
End Sub
Public Sub LGFrost(control As IRibbonControl)
    ApplyGlass "frost", False
End Sub
Public Sub LGBlue(control As IRibbonControl)
    ApplyGlass "blue", False
End Sub
Public Sub LGFlow(control As IRibbonControl)
    ApplyGlass "clear", True
End Sub
Private Function IsMaterial(ByVal p As String) As Boolean
    IsMaterial = InStr(1, "|crystal|thin|thick|diamond|amber|jade|amethyst|aquamarine|rose|aurora|smoke|satin|", "|" & p & "|", vbBinaryCompare) > 0 And Len(p) > 0 And InStr(p, "|") = 0
End Function
Public Sub LGCrystal(control As IRibbonControl)
    ApplyGlass "crystal", False
End Sub
Public Sub LGMaterial(control As IRibbonControl)
    On Error GoTo Failed
    Dim p As String, v As String, sh As Shape, sl As Slide, prior As String
    GetSelection sl, sh
    p = LCase$(sh.Tags.Item(PRESETKEY))
    If Not IsMaterial(p) Then p = "crystal"
    p = LCase$(Trim$(InputBox("Preset: crystal / thin / thick / diamond / amber / jade / amethyst / aquamarine / rose / aurora / smoke / satin", "Glass material library", p)))
    If p = "" Then Exit Sub
    If Not IsMaterial(p) Then Err.Raise vbObjectError + 70, , "Unknown material"
    prior = "preset"
    If LCase$(sh.Tags.Item(PRESETKEY)) = p And sh.Tags.Item(MATOPT) <> "" Then prior = LCase$(sh.Tags.Item(MATOPT))
    v = LCase$(Trim$(InputBox("Use preset or key=value;key=value. Example: thickness=1.2;ior=1.5;color=#55bba0. Other keys: bevel, roughness, color2, density, dispersion, reflection, radius.", "Optical parameters", prior)))
    If v = "" Then Exit Sub
    ApplyGlass p, False, v
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub
Private Function MaterialArgs(ByVal v As String) As String
    Dim item As Variant, pair As Variant, key As String, valstr As String
    Dim lo As Double, hi As Double, i As Long, ch As String
    If v = "" Or LCase$(v) = "preset" Then Exit Function
    If Len(v) > 240 Then Err.Raise vbObjectError + 71, , "Too many parameters"
    For Each item In Split(LCase$(v), ";")
        pair = Split(Trim$(CStr(item)), "=")
        If UBound(pair) <> 1 Then Err.Raise vbObjectError + 72, , "Expected key=value"
        key = Trim$(pair(0)): valstr = Trim$(pair(1))
        Select Case key
            Case "color", "color2"
                If Len(valstr) <> 7 Or Left$(valstr, 1) <> "#" Then Err.Raise vbObjectError + 73, , "Expected #RRGGBB"
                For i = 2 To 7
                    ch = Mid$(valstr, i, 1)
                    If InStr(1, "0123456789abcdef", ch, vbBinaryCompare) = 0 Then Err.Raise vbObjectError + 73, , "Invalid color"
                Next i
            Case Else
                Select Case key
                    Case "thickness": lo = 0.05: hi = 3
                    Case "ior": lo = 1: hi = 2.4
                    Case "bevel": lo = 0.035: hi = 0.5
                    Case "roughness": lo = 0: hi = 1
                    Case "density": lo = 0: hi = 2
                    Case "dispersion": lo = 0: hi = 0.04
                    Case "reflection": lo = 0: hi = 1.5
                    Case "radius": lo = 0: hi = 0.5
                    Case Else: Err.Raise vbObjectError + 74, , "Unknown property " & key
                End Select
                If Not ValidNumber(valstr, lo, hi, False) Then Err.Raise vbObjectError + 75, , "Invalid property " & key
        End Select
        MaterialArgs = MaterialArgs & " --" & key & " " & Q(valstr)
    Next item
End Function
Public Sub LGRefresh(control As IRibbonControl)
    On Error GoTo Failed
    Dim s As Slide, sh As Shape, p As String
    GetSelection s, sh
    p = LCase$(sh.Tags.Item(PRESETKEY))
    If p = "" Then Err.Raise vbObjectError + 51, , "Apply a glass material first."
    ApplyGlass p, LCase$(sh.Tags.Item(MODE)) = "flow", LCase$(sh.Tags.Item(MATOPT))
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub
Public Sub LGRemove(control As IRibbonControl)
    On Error GoTo Failed
    Dim s As Slide, sh As Shape
    GetSelection s, sh
    If sh.Tags.Item(MODE) = "" Then Exit Sub
    Application.StartNewUndoEntry
    RemovePictures s, CStr(sh.Id), 0
    sh.Fill.Visible = CLng(sh.Tags.Item(FILLKEY))
    sh.Line.Visible = CLng(sh.Tags.Item(LINEKEY))
    sh.Tags.Delete MODE
    sh.Tags.Delete PRESETKEY
    sh.Tags.Delete FILLKEY
    sh.Tags.Delete LINEKEY
    If sh.Tags.Item(MATOPT) <> "" Then sh.Tags.Delete MATOPT
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub
Public Sub LGSettings(control As IRibbonControl)
    Dim a As String, b As String, c As String, d As String, e As String, f As String
    a = InputBox("Refraction strength: 0 to 2 (1 is default)", "Liquid Glass", GetSetting(APPNAME, SECTION, "Strength", "1"))
    If a = "" Then Exit Sub
    b = InputBox("Corner radius as a fraction of short side: 0 to 0.5; auto = preset", "Liquid Glass", GetSetting(APPNAME, SECTION, "Radius", "auto"))
    If b = "" Then Exit Sub
    c = InputBox("Blur: 0 to 24; auto = preset", "Liquid Glass", GetSetting(APPNAME, SECTION, "Blur", "auto"))
    If c = "" Then Exit Sub
    d = InputBox("Tint: 0 to 0.65; auto = preset", "Liquid Glass", GetSetting(APPNAME, SECTION, "Tint", "auto"))
    If d = "" Then Exit Sub
    e = InputBox("Native animation duration in seconds: 0.1 to 10", "Liquid Glass", GetSetting(APPNAME, SECTION, "Duration", "0.65"))
    If e = "" Then Exit Sub
    f = InputBox("Flow loop duration in seconds: 1 to 4", "Liquid Glass", GetSetting(APPNAME, SECTION, "LoopSeconds", "2"))
    If f = "" Then Exit Sub
    If Not ValidNumber(a, 0, 2, False) Or Not ValidNumber(b, 0, 0.5, True) Or Not ValidNumber(c, 0, 24, True) Or Not ValidNumber(d, 0, 0.65, True) Or Not ValidNumber(e, 0.1, 10, False) Or Not ValidNumber(f, 1, 4, False) Then
        MsgBox "Invalid parameter. Use a decimal point, not a comma.", vbExclamation
        Exit Sub
    End If
    SaveSetting APPNAME, SECTION, "Strength", a
    SaveSetting APPNAME, SECTION, "Radius", LCase$(b)
    SaveSetting APPNAME, SECTION, "Blur", LCase$(c)
    SaveSetting APPNAME, SECTION, "Tint", LCase$(d)
    SaveSetting APPNAME, SECTION, "Duration", e
    SaveSetting APPNAME, SECTION, "LoopSeconds", f
    MsgBox "Settings saved. Apply or refresh a material to see the change.", vbInformation
End Sub
Private Function ValidNumber(ByVal s As String, ByVal lo As Double, ByVal hi As Double, ByVal autoOK As Boolean) As Boolean
    Dim i As Long, ch As String, dots As Long, digits As Long
    If autoOK And LCase$(s) = "auto" Then
        ValidNumber = True
        Exit Function
    End If
    For i = 1 To Len(s)
        ch = Mid$(s, i, 1)
        If ch = "." Then
            dots = dots + 1
        ElseIf ch >= "0" And ch <= "9" Then
            digits = digits + 1
        Else
            Exit Function
        End If
    Next
    If dots > 1 Or digits = 0 Or Len(s) > 12 Then Exit Function
    ValidNumber = (Val(s) >= lo And Val(s) <= hi)
End Function

Private Sub GetSelection(ByRef s As Slide, ByRef sh As Shape)
    If Presentations.Count = 0 Then Err.Raise vbObjectError + 10, , "Open a presentation first."
    If ActiveWindow.Selection.Type <> ppSelectionShapes And ActiveWindow.Selection.Type <> ppSelectionText Then Err.Raise vbObjectError + 11, , "Select one text box."
    If ActiveWindow.Selection.ShapeRange.Count <> 1 Then Err.Raise vbObjectError + 12, , "Select one text box."
    Set s = ActiveWindow.View.Slide
    Set sh = ActiveWindow.Selection.ShapeRange(1)
    If sh.Type <> msoTextBox And sh.Type <> msoAutoShape And sh.Type <> msoFreeform Then Err.Raise vbObjectError + 13, , "Select an ungrouped closed shape or text box."
    If Abs(sh.Rotation) > 0.01 And Abs(sh.Rotation - 360) > 0.01 Then Err.Raise vbObjectError + 16, , "Rotated shapes are not supported in v0.1."
    Dim testShape As Shape
    Set testShape = s.Shapes(sh.ZOrderPosition)
    If testShape.Id <> sh.Id Then Err.Raise vbObjectError + 17, , "Ungroup the text shape first."
End Sub
Private Function Q(ByVal s As String) As String
    Q = Chr$(34) & s & Chr$(34)
End Function
Private Function OptionArg(ByVal key As String, ByVal flag As String, ByVal fallback As String, ByVal lo As Double, ByVal hi As Double) As String
    Dim v As String
    v = GetSetting(APPNAME, SECTION, key, fallback)
    If LCase$(v) = "auto" Then Exit Function
    If Not ValidNumber(v, lo, hi, False) Then Err.Raise vbObjectError + 19, , "Invalid setting: " & key
    OptionArg = " " & flag & " " & v
End Function
Private Sub RemovePictures(ByVal s As Slide, ByVal key As String, ByVal keepId As Long)
    Dim i As Long
    For i = s.Shapes.Count To 1 Step -1
        If s.Shapes(i).Id <> keepId And s.Shapes(i).Tags.Item(OWNER) = key Then s.Shapes(i).Delete
    Next i
End Sub
Private Function GlassPicture(ByVal s As Slide, ByVal sh As Shape) As Shape
    Dim i As Long
    For i = 1 To s.Shapes.Count
        If s.Shapes(i).Tags.Item(OWNER) = CStr(sh.Id) Then
            Set GlassPicture = s.Shapes(i)
            Exit Function
        End If
    Next i
End Function

Private Sub ApplyGlass(ByVal material As String, ByVal flow As Boolean, Optional ByVal custom As String = "")
    Dim s As Slide, sh As Shape, clone As Slide, dr As SlideRange, pic As Shape
    Dim fs As Object, shell As Object, root As String, temp As String, bg As String, output As String, cmd As String
    Dim sw As Double, shgt As Double, renderScale As Double, imgW As Long, imgH As Long
    Dim x As Long, y As Long, w As Long, h As Long, z As Long, i As Long, status As Long
    Dim f As Long, seconds As Double, oldFill As Long, oldLine As Long, firstApply As Boolean
    Dim savedErr As String, ownerKey As String, maskPath As String, matArgs As String
    Dim maskShape As Shape, optical As Boolean, renderer As String
    On Error GoTo Failed
    GetSelection s, sh
    optical = IsMaterial(material)
    If optical Then
        matArgs = MaterialArgs(custom)
    Else
        If material <> "clear" And material <> "frost" And material <> "blue" Then Err.Raise vbObjectError + 77, , "Unknown material"
        If sh.Type = msoFreeform Then Err.Raise vbObjectError + 76, , "Use the material library for custom shapes."
        If sh.Type = msoAutoShape Then
            If sh.AutoShapeType <> msoShapeRectangle And sh.AutoShapeType <> msoShapeRoundedRectangle Then Err.Raise vbObjectError + 76, , "Use the material library for this shape."
        End If
    End If
    root = GetSetting(APPNAME, SECTION, "InstallRoot", "")
    If root = "" Then Err.Raise vbObjectError + 20, , "Run install.ps1 first."
    Set fs = CreateObject("Scripting.FileSystemObject")
    If Not fs.FileExists(root & "\.venv\Scripts\python.exe") Or Not fs.FileExists(root & "\src\glass.py") Then Err.Raise vbObjectError + 21, , "Renderer not installed."
    sw = ActivePresentation.PageSetup.SlideWidth
    shgt = ActivePresentation.PageSetup.SlideHeight
    If sh.Left < 0 Or sh.Top < 0 Or sh.Left + sh.Width > sw + 0.01 Or sh.Top + sh.Height > shgt + 0.01 Then Err.Raise vbObjectError + 22, , "The selected text box must be inside the slide."
    renderScale = 2.5
    If sw * renderScale > 2400 Then renderScale = 2400 / sw
    If shgt * renderScale > 1600 Then renderScale = 1600 / shgt
    If optical And sh.Width * sh.Height * renderScale * renderScale > 1500000 Then renderScale = Sqr(1500000 / (sh.Width * sh.Height))
    If flow And sh.Width * sh.Height * renderScale * renderScale > 650000 Then renderScale = Sqr(650000 / (sh.Width * sh.Height))
    imgW = CLng(sw * renderScale): imgH = CLng(shgt * renderScale)
    x = CLng(sh.Left * imgW / sw): y = CLng(sh.Top * imgH / shgt)
    w = CLng((sh.Left + sh.Width) * imgW / sw) - x
    h = CLng((sh.Top + sh.Height) * imgH / shgt) - y
    If w < 8 Or h < 8 Then Err.Raise vbObjectError + 23, , "The text box is too small."
    temp = fs.BuildPath(fs.GetSpecialFolder(2).Path, fs.GetTempName)
    fs.CreateFolder temp
    bg = fs.BuildPath(temp, "background.png")
    If flow Then
        output = fs.BuildPath(temp, "glass.gif")
    Else
        output = fs.BuildPath(temp, "glass.png")
    End If
    z = sh.ZOrderPosition: ownerKey = CStr(sh.Id)
    ' Only duplicate slide is changed for snapshot; source text and lower objects are not rasterized into the textbox.
    Application.StartNewUndoEntry
    Set dr = s.Duplicate
    Set clone = dr(1)
    For i = clone.Shapes.Count To z Step -1
        clone.Shapes(i).Delete
    Next i
    RemovePictures clone, ownerKey, 0
    clone.Export bg, "PNG", imgW, imgH
    clone.Delete
    Set clone = Nothing
    If optical And sh.Type <> msoTextBox Then
        Set dr = s.Duplicate: Set clone = dr(1)
        For i = clone.Shapes.Count To 1 Step -1
            If i <> z Then clone.Shapes(i).Delete
        Next i
        Set maskShape = clone.Shapes(1)
        clone.FollowMasterBackground = msoFalse
        clone.DisplayMasterShapes = msoFalse
        clone.Background.Fill.Solid
        clone.Background.Fill.ForeColor.RGB = RGB(0, 0, 0)
        clone.Background.Fill.Transparency = 0
        maskShape.Fill.Visible = msoTrue
        maskShape.Fill.Solid
        maskShape.Fill.ForeColor.RGB = RGB(255, 255, 255)
        maskShape.Fill.Transparency = 0
        maskShape.Line.Visible = msoFalse
        If maskShape.HasTextFrame = msoTrue Then maskShape.TextFrame.TextRange.Text = ""
        On Error Resume Next
        maskShape.Shadow.Visible = msoFalse
        maskShape.ThreeD.Visible = msoFalse
        maskShape.Glow.Radius = 0
        maskShape.SoftEdge.Radius = 0
        maskShape.Reflection.Type = 0
        On Error GoTo Failed
        maskPath = fs.BuildPath(temp, "mask.png")
        clone.Export maskPath, "PNG", imgW, imgH
        clone.Delete: Set clone = Nothing
    End If
    renderer = "\src\glass.py"
    If optical Then renderer = "\src\materials.py"
    cmd = Q(root & "\.venv\Scripts\python.exe") & " " & Q(root & renderer) & " " & Q(bg) & " " & Q(output)
    cmd = cmd & " " & CStr(x) & " " & CStr(y) & " " & CStr(w) & " " & CStr(h) & " --preset " & material
    If optical Then
        cmd = cmd & matArgs
        If maskPath <> "" Then cmd = cmd & " --mask " & Q(maskPath)
    Else
        cmd = cmd & OptionArg("Strength", "--strength", "1", 0, 2)
        cmd = cmd & OptionArg("Radius", "--radius", "auto", 0, 0.5)
        cmd = cmd & OptionArg("Blur", "--blur", "auto", 0, 24)
        cmd = cmd & OptionArg("Tint", "--tint", "auto", 0, 0.65)
    End If
    If flow Then
        seconds = Val(GetSetting(APPNAME, SECTION, "LoopSeconds", "2"))
        If seconds < 1 Or seconds > 4 Then seconds = 2
        f = CLng(seconds * 12)
        If w * CDbl(h) * f > 24000000 Then f = Int(24000000 / (w * CDbl(h)))
        If f < 8 Then Err.Raise vbObjectError + 24, , "Text box is too large for flow animation."
        cmd = cmd & " --frames " & CStr(f) & " --fps 12"
    End If
    Set shell = CreateObject("WScript.Shell")
    status = shell.Run(cmd, 0, True)
    If status <> 0 Or Not fs.FileExists(output) Then Err.Raise vbObjectError + 25, , "Renderer failed (code " & CStr(status) & ")."
    firstApply = (sh.Tags.Item(MODE) = "")
    If firstApply Then
        oldFill = sh.Fill.Visible: oldLine = sh.Line.Visible
    Else
        oldFill = CLng(sh.Tags.Item(FILLKEY)): oldLine = CLng(sh.Tags.Item(LINEKEY))
    End If
    ' Embed the picture; move it immediately below the original text.
    Set pic = s.Shapes.AddPicture(output, msoFalse, msoTrue, sh.Left, sh.Top, sh.Width, sh.Height)
    pic.Name = "Liquid Glass " & CStr(pic.Id)
    pic.Tags.Add OWNER, ownerKey
    pic.AlternativeText = "Generated glass material for text box " & sh.Name
    Do While pic.ZOrderPosition > sh.ZOrderPosition
        pic.ZOrder msoSendBackward
    Loop
    ' Keep native text, original fill/line formatting and original text animation objects.
    If firstApply Then
        sh.Tags.Add FILLKEY, CStr(oldFill)
        sh.Tags.Add LINEKEY, CStr(oldLine)
    End If
    sh.Fill.Visible = msoFalse
    sh.Line.Visible = msoFalse
    sh.Tags.Add PRESETKEY, material
    If optical Then
        If custom = "" Then custom = "preset"
        sh.Tags.Add MATOPT, custom
    ElseIf sh.Tags.Item(MATOPT) <> "" Then
        sh.Tags.Delete MATOPT
    End If
    If flow Then
        sh.Tags.Add MODE, "flow"
    Else
        sh.Tags.Add MODE, "static"
    End If
    RemovePictures s, ownerKey, pic.Id
    On Error Resume Next
    ActiveWindow.View.GotoSlide s.SlideIndex
    sh.Select
    fs.DeleteFolder temp, True
    Exit Sub
Failed:
    savedErr = Err.Description
    On Error Resume Next
    If Not clone Is Nothing Then clone.Delete
    If Not pic Is Nothing Then pic.Delete
    If firstApply And Not sh Is Nothing Then
        sh.Fill.Visible = oldFill
        sh.Line.Visible = oldLine
        sh.Tags.Delete MODE: sh.Tags.Delete PRESETKEY
        sh.Tags.Delete FILLKEY: sh.Tags.Delete LINEKEY
        If sh.Tags.Item(MATOPT) <> "" Then sh.Tags.Delete MATOPT
    End If
    If Len(temp) > 0 Then
        If fs.FolderExists(temp) Then fs.DeleteFolder temp, True
    End If
    If Not s Is Nothing Then ActiveWindow.View.GotoSlide s.SlideIndex
    If Not sh Is Nothing Then sh.Select
    MsgBox savedErr, vbExclamation, "Liquid Glass"
End Sub

Public Sub LGFade(control As IRibbonControl)
    AddNativeEffect msoAnimEffectFade
End Sub
Public Sub LGZoom(control As IRibbonControl)
    AddNativeEffect msoAnimEffectFadedZoom
End Sub
Public Sub LGShimmer(control As IRibbonControl)
    AddNativeEffect msoAnimEffectGrowShrink
End Sub
Private Sub AddNativeEffect(ByVal kind As MsoAnimEffect)
    On Error GoTo Failed
    Dim s As Slide, sh As Shape, pic As Shape, a As Effect, b As Effect, dur As Double
    GetSelection s, sh
    Set pic = GlassPicture(s, sh)
    If pic Is Nothing Then Err.Raise vbObjectError + 26, , "Apply glass first."
    dur = Val(GetSetting(APPNAME, SECTION, "Duration", "0.65"))
    If dur < 0.1 Or dur > 10 Then dur = 0.65
    Application.StartNewUndoEntry
    Set a = s.TimeLine.MainSequence.AddEffect(Shape:=pic, effectId:=kind, trigger:=msoAnimTriggerOnPageClick)
    a.Timing.Duration = dur
    Set b = s.TimeLine.MainSequence.AddEffect(Shape:=sh, effectId:=kind, trigger:=msoAnimTriggerWithPrevious)
    b.Timing.Duration = dur
    If kind = msoAnimEffectGrowShrink Then
        a.Timing.AutoReverse = msoTrue
        b.Timing.AutoReverse = msoTrue
        ' Set amplitude on existing scale behavior when available.
        Dim bh As AnimationBehavior
        For Each bh In a.Behaviors
            If bh.Type = msoAnimTypeScale Then
                bh.ScaleEffect.FromX = 100: bh.ScaleEffect.FromY = 100
                bh.ScaleEffect.ToX = 106: bh.ScaleEffect.ToY = 106
            End If
        Next bh
        For Each bh In b.Behaviors
            If bh.Type = msoAnimTypeScale Then
                bh.ScaleEffect.FromX = 100: bh.ScaleEffect.FromY = 100
                bh.ScaleEffect.ToX = 106: bh.ScaleEffect.ToY = 106
            End If
        Next bh
    End If
    Exit Sub
Failed:
    Dim message As String: message = Err.Description
    On Error Resume Next
    If Not b Is Nothing Then b.Delete
    If Not a Is Nothing Then a.Delete
    MsgBox message, vbExclamation, "Liquid Glass"
End Sub
