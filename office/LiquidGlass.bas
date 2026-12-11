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
Private Const DEFAULT_OPTICAL As String = "liquid"

Private Const ROLEKEY As String = "LG_ROLE"
Private Const INSTANCEKEY As String = "LG_INSTANCE"
Private Const VERSIONKEY As String = "LG_VERSION"
Private Const HOMEKEY As String = "LG_HOME"
Private Const SCHEMA As String = "1"
Private Const STYLEKEY As String = "LG_STYLE_ID"
Private copiedPreset As String, copiedMode As String, copiedOptions As String, copiedStyleID As String
Private copiedDoc As Presentation

Private Type LGGuid
    octets(0 To 15) As Byte
End Type
#If VBA7 Then
Private Declare PtrSafe Function CoCreateGuid Lib "ole32.dll" (ByRef guid As LGGuid) As Long
#Else
Private Declare Function CoCreateGuid Lib "ole32.dll" (ByRef guid As LGGuid) As Long
#End If

Private Function NewInstance() As String
    Dim value As LGGuid, i As Long
    If CoCreateGuid(value) <> 0 Then Err.Raise vbObjectError + 80, , "Cannot create a component ID."
    For i = 0 To 15
        NewInstance = NewInstance & Right$("0" & Hex$(value.octets(i)), 2)
    Next i
End Function

Private Sub Reject(ByVal reason As String)
    Err.Raise vbObjectError + 81, "Liquid Glass", reason
End Sub

Public Sub LGClear(control As IRibbonControl)
    ApplyGlass "clear", "static"
End Sub
Public Sub LGFrost(control As IRibbonControl)
    ApplyGlass "frost", "static"
End Sub
Public Sub LGBlue(control As IRibbonControl)
    ApplyGlass "blue", "static"
End Sub
Public Sub LGFlow(control As IRibbonControl)
    ApplyGlass "clear", "flow"
End Sub
Private Function IsMaterial(ByVal p As String) As Boolean
    IsMaterial = InStr(1, "|liquid|crystal|thin|thick|diamond|amber|jade|amethyst|aquamarine|rose|aurora|smoke|satin|", "|" & p & "|", vbBinaryCompare) > 0 And Len(p) > 0 And InStr(p, "|") = 0
End Function
Public Sub LGLiquid(control As IRibbonControl)
    ApplyGlass DEFAULT_OPTICAL, "static"
End Sub
Public Sub LGCrystal(control As IRibbonControl)
    ApplyGlass "crystal", "static"
End Sub
Public Sub LGMaterial(control As IRibbonControl)
    On Error GoTo Failed
    Dim p As String, v As String, sh As Shape, sl As Slide, prior As String
    Set sh = SelectedSource(sl)
    p = LCase$(sh.Tags.Item(PRESETKEY))
    If Not IsMaterial(p) Then p = DEFAULT_OPTICAL
    p = LCase$(Trim$(InputBox("Preset: liquid / crystal / thin / thick / diamond / amber / jade / amethyst / aquamarine / rose / aurora / smoke / satin", "Glass material library", p)))
    If p = "" Then Exit Sub
    If Not IsMaterial(p) Then Err.Raise vbObjectError + 70, , "Unknown material"
    prior = "preset"
    If LCase$(sh.Tags.Item(PRESETKEY)) = p And sh.Tags.Item(MATOPT) <> "" Then prior = LCase$(sh.Tags.Item(MATOPT))
    v = LCase$(Trim$(InputBox("Use preset or key=value;key=value. Example: thickness=1.2;ior=1.5;color=#55bba0. Other keys: bevel, roughness, color2, density, dispersion, reflection, radius, localbevel, smooth, profile, light, rimpx, readable.", "Optical parameters", prior)))
    If v = "" Then Exit Sub
    ApplyGlass p, "static", v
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
                    Case "localbevel", "smooth", "profile": lo = 0: hi = 1
                    Case "light": lo = 0: hi = 360
                    Case "rest": lo = 0: hi = 0.25
                    Case "apart": lo = 0: hi = 0.35
                    Case "bridge": lo = 0: hi = 0.5
                    Case "gap": lo = 0.02: hi = 0.4
                    Case "period": lo = 1: hi = 4
                    Case "rimpx": lo = 0: hi = 512
                    Case "readable"
                        lo = 0: hi = 2
                        If Len(valstr) <> 1 Then Reject "Readable must be 0, 1 or 2."
                    Case Else: Err.Raise vbObjectError + 74, , "Unknown property " & key
                End Select
                If Not ValidNumber(valstr, lo, hi, False) Then Err.Raise vbObjectError + 75, , "Invalid property " & key
        End Select
        MaterialArgs = MaterialArgs & " --" & key & " " & Q(valstr)
    Next item
End Function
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

Private Sub WriteTag(ByVal sh As Shape, ByVal key As String, ByVal value As String)
    If sh.Tags.Item(key) = UCase$(value) Then Exit Sub
    If value = "" Then
        sh.Tags.Delete key
    Else
        sh.Tags.Add key, value
    End If
    If UCase$(sh.Tags.Item(key)) <> UCase$(value) Then Reject "Failed to write " & key
End Sub

Private Sub Stamp(ByVal sh As Shape, ByVal role As String, ByVal uid As String)
    WriteTag sh, ROLEKEY, role
    WriteTag sh, VERSIONKEY, SCHEMA
    WriteTag sh, INSTANCEKEY, uid
End Sub

Private Function GroupHome(ByVal s As Slide, ByVal frame As Shape) As String
    GroupHome = CStr(s.SlideID) & ":" & CStr(frame.Id)
End Function

' Capture only keys we own. Never discard other add-ins' tags.
Private Function Metadata(ByVal sh As Shape) As Variant
    Dim data As Variant, i As Long
    data = Array(OWNER, MODE, PRESETKEY, FILLKEY, LINEKEY, MATOPT, ROLEKEY, INSTANCEKEY, VERSIONKEY, HOMEKEY, STYLEKEY)
    For i = 0 To UBound(data)
        data(i) = Array(data(i), sh.Tags.Item(CStr(data(i))))
    Next i
    Metadata = data
End Function

Private Sub RestoreTags(ByVal sh As Shape, ByVal data As Variant, Optional ByVal wipe As Boolean = False)
    Dim pair As Variant
    For Each pair In data
        If wipe Then
            WriteTag sh, CStr(pair(0)), ""
        Else
            WriteTag sh, CStr(pair(0)), CStr(pair(1))
        End If
    Next pair
End Sub

Private Function IsSourceShape(ByVal sh As Shape) As Boolean
    IsSourceShape = sh.Type = msoAutoShape Or sh.Type = msoFreeform Or sh.Type = msoTextBox
End Function

Private Function VisibilityFlag(ByVal value As String) As Long
    If value <> "0" And value <> "-1" Then Reject "Source formatting metadata is damaged."
    VisibilityFlag = CLng(value)
End Function

Private Function Detached(ByVal sh As Shape) As Boolean
    Detached = sh.Tags.Item(ROLEKEY) <> "" Or sh.Tags.Item(INSTANCEKEY) <> "" Or sh.Tags.Item(VERSIONKEY) <> ""
End Function

Private Sub InspectPair(ByVal frame As Shape, ByRef source As Shape, ByRef plate As Shape)
    Dim uid As String
    If frame.Type <> msoGroup Or frame.Tags.Item(ROLEKEY) <> "GROUP" Then Reject "Select an intact glass component, not a design group."
    uid = frame.Tags.Item(INSTANCEKEY)
    If frame.Tags.Item(VERSIONKEY) <> SCHEMA Or Len(uid) <> 32 Or uid Like "*[!0-9A-F]*" Then Reject "Unsupported glass component version or ID."
    If frame.GroupItems.Count <> 2 Then Reject "The glass group was edited. Restore its original two members first."
    Set plate = frame.GroupItems(1)
    Set source = frame.GroupItems(2)
    If plate.Tags.Item(ROLEKEY) <> "MATERIAL" Or source.Tags.Item(ROLEKEY) <> "SOURCE" Then Reject "Expected the source above its glass material."
    If plate.Tags.Item(INSTANCEKEY) <> uid Or plate.Tags.Item(VERSIONKEY) <> SCHEMA Then Reject "Mismatched glass material."
    If source.Tags.Item(INSTANCEKEY) <> uid Or source.Tags.Item(VERSIONKEY) <> SCHEMA Then Reject "Mismatched glass source."
    If Not IsSourceShape(source) Or source.Tags.Item(MODE) = "" Then Reject "Missing glass source."
    If plate.Type <> msoAutoShape And plate.Type <> msoPicture Then Reject "Unsupported material layer."
    Select Case LCase$(source.Tags.Item(MODE))
        Case "static", "flow", "fusion"
        Case Else: Reject "Unknown component type."
    End Select
End Sub

Private Function TopIndex(ByVal s As Slide, ByVal frame As Shape) As Long
    Dim i As Long
    ' PowerPoint can count group members in ZOrderPosition. Shapes.Item only counts top-level objects.
    For i = 1 To s.Shapes.Count
        If s.Shapes(i).Id = frame.Id Then TopIndex = i: Exit Function
    Next i
End Function

Private Sub Resolve(ByVal s As Slide, ByVal frame As Shape, ByRef source As Shape, ByRef plate As Shape)
    Dim candidate As Shape, flag As Long
    Set plate = Nothing
    If frame.Child = msoTrue Then Reject "Move this component out of its outer design group first."
    If TopIndex(s, frame) = 0 Then Reject "Select a top-level component."
    If frame.Type = msoGroup Then
        InspectPair frame, source, plate
    Else
        If Detached(frame) Then Reject "Detached glass layer. Undo ungrouping before editing this component."
        If frame.Tags.Item(OWNER) <> "" Or Not IsSourceShape(frame) Then Reject "Select a shape, text box or complete glass group."
        Set source = frame
        If source.Tags.Item(MODE) = "" Then Exit Sub
        ' Legacy ownership is slide-local. Refuse orphaned or ambiguous links.
        For Each candidate In s.Shapes
            If candidate.Tags.Item(OWNER) = CStr(source.Id) Then
                If Not plate Is Nothing Then Reject "Multiple legacy material layers found."
                If candidate.Type <> msoPicture Or Detached(candidate) Or candidate.ZOrderPosition >= source.ZOrderPosition Then Reject "Invalid legacy material layer."
                Set plate = candidate
            End If
        Next candidate
        If plate Is Nothing Then Reject "Legacy material missing. Select the original source with its matching picture."
    End If
    flag = VisibilityFlag(source.Tags.Item(FILLKEY))
    flag = VisibilityFlag(source.Tags.Item(LINEKEY))
End Sub

Private Function SelectedFrame(ByVal sh As Shape) As Shape
    If sh.Child = msoTrue Then Set sh = sh.ParentGroup
    If sh.Child = msoTrue Then Reject "Nested groups cannot be edited safely."
    Set SelectedFrame = sh
End Function

Private Function CurrentSlide() As Slide
    If Presentations.Count = 0 Then Reject "Open a presentation first."
    Set CurrentSlide = ActiveWindow.View.Slide
End Function

Private Function SelectionTargets() As Collection
    Dim selected As ShapeRange, sh As Shape, frame As Shape, targets As New Collection
    Dim j As Long, duplicate As Boolean
    If ActiveWindow.Selection.Type <> ppSelectionShapes And ActiveWindow.Selection.Type <> ppSelectionText Then Reject "Select a shape or glass component."
    Set selected = ActiveWindow.Selection.ShapeRange
    ' Deduplicate sibling selections and order by stacking position.
    For Each sh In selected
        Set frame = SelectedFrame(sh)
        duplicate = False
        For j = 1 To targets.Count
            If targets(j).Id = frame.Id Then duplicate = True: Exit For
            If targets(j).ZOrderPosition > frame.ZOrderPosition Then Exit For
        Next j
        If Not duplicate Then
            If j > targets.Count Then
                targets.Add frame
            Else
                targets.Add frame, Before:=j
            End If
        End If
    Next sh
    If targets.Count = 0 Then Reject "Select a shape or glass component."
    Set SelectionTargets = targets
End Function

Private Sub GetSelection(ByRef s As Slide, ByRef frame As Shape)
    Dim targets As Collection
    Set s = CurrentSlide()
    Set targets = SelectionTargets()
    If targets.Count <> 1 Then Reject "Select a single component."
    Set frame = targets(1)
End Sub

Private Function SelectedSource(ByRef s As Slide) As Shape
    Dim frame As Shape, source As Shape, plate As Shape
    GetSelection s, frame
    Resolve s, frame, source, plate
    Set SelectedSource = source
End Function

Private Function MatchesMember(ByVal test As Shape, ByVal frame As Shape, ByVal source As Shape, ByVal plate As Shape) As Boolean
    If test Is Nothing Then Exit Function
    MatchesMember = test.Id = frame.Id Or test.Id = source.Id
    If Not plate Is Nothing Then MatchesMember = MatchesMember Or test.Id = plate.Id
End Function

Private Sub CheckSequence(ByVal seq As Sequence, ByVal frame As Shape, ByVal source As Shape, ByVal plate As Shape)
    Dim fx As Effect, i As Long
    For i = 1 To seq.Count
        Set fx = seq(i)
        If MatchesMember(fx.Shape, frame, source, plate) Then Reject "Regrouping would remove an animation. Remove it first, or refresh a static component in place."
        If fx.Timing.TriggerType = msoAnimTriggerOnShapeClick Then
            If MatchesMember(fx.Timing.TriggerShape, frame, source, plate) Then Reject "This object triggers an animation. Remove its trigger before regrouping."
        End If
    Next i
End Sub

Private Sub CheckRegroup(ByVal s As Slide, ByVal frame As Shape, ByVal source As Shape, ByVal plate As Shape)
    Dim i As Long
    If s.TimeLine.MainSequence.Count > 0 Then CheckSequence s.TimeLine.MainSequence, frame, source, plate
    For i = 1 To s.TimeLine.InteractiveSequences.Count
        CheckSequence s.TimeLine.InteractiveSequences(i), frame, source, plate
    Next i
End Sub

Private Function ComponentId(ByVal s As Slide, ByVal frame As Shape) As String
    ' Copies keep their tags. Only the instance being edited receives a new ID.
    Dim page As Slide, other As Shape, uid As String
    If frame.Type <> msoGroup Then
        ComponentId = NewInstance()
        Exit Function
    End If
    uid = frame.Tags.Item(INSTANCEKEY)
    If frame.Tags.Item(HOMEKEY) <> GroupHome(s, frame) Then
        ' Some hosts renumber objects on reopen. Retain the ID unless another
        ' component with this same ID still exists in the current presentation.
        For Each page In ActivePresentation.Slides
            For Each other In page.Shapes
                If page.SlideID <> s.SlideID Or other.Id <> frame.Id Then
                    If other.Tags.Item(ROLEKEY) = "GROUP" And other.Tags.Item(INSTANCEKEY) = uid Then
                        ComponentId = NewInstance()
                        Exit Function
                    End If
                End If
            Next other
        Next page
    End If
    ComponentId = uid
End Function

Private Sub StampGroup(ByVal s As Slide, ByVal frame As Shape, ByVal uid As String)
    Stamp frame, "GROUP", uid
    WriteTag frame, HOMEKEY, GroupHome(s, frame)
End Sub

Private Sub MarkSource(ByVal source As Shape, ByVal uid As String, ByVal material As String, ByVal kind As String, ByVal custom As String, ByVal linkedID As String)
    If source.Tags.Item(MODE) = "" Then
        WriteTag source, FILLKEY, CStr(source.Fill.Visible)
        WriteTag source, LINEKEY, CStr(source.Line.Visible)
        source.Fill.Visible = msoFalse
        source.Line.Visible = msoFalse
    End If
    If linkedID <> "" And kind = "static" Then WriteTag source, STYLEKEY, linkedID
    Stamp source, "SOURCE", uid
    WriteTag source, PRESETKEY, material
    WriteTag source, MATOPT, custom
    WriteTag source, MODE, kind
End Sub

Private Function JoinPair(ByVal s As Slide, ByVal source As Shape, ByVal plate As Shape) As Shape
    Dim n As Long, plateIndex As Long, sourceIndex As Long
    ' New material is created at the top. Keep unrelated layers in their order.
    For n = 1 To s.Shapes.Count
        If plate.ZOrderPosition < source.ZOrderPosition Then Exit For
        plate.ZOrder msoSendBackward
    Next n
    plateIndex = TopIndex(s, plate)
    sourceIndex = TopIndex(s, source)
    If plateIndex = 0 Or plateIndex + 1 <> sourceIndex Then Reject "Cannot position the material safely."
    Set JoinPair = s.Shapes.Range(Array(plateIndex, sourceIndex)).Group
End Function

Private Sub SplitPair(ByVal frame As Shape, ByRef source As Shape, ByRef plate As Shape)
    Dim parts As ShapeRange, member As Shape
    Set parts = frame.Ungroup
    For Each member In parts
        If member.Tags.Item(ROLEKEY) = "SOURCE" Then Set source = member
        If member.Tags.Item(ROLEKEY) = "MATERIAL" Then Set plate = member
    Next member
End Sub

Private Sub RestorePair(ByVal s As Slide, ByVal source As Shape, ByVal plate As Shape, ByVal oldName As String)
    Dim recovered As Shape
    Set recovered = JoinPair(s, source, plate)
    StampGroup s, recovered, source.Tags.Item(INSTANCEKEY)
    recovered.Name = oldName
End Sub

Private Sub ReplaceStill(ByVal s As Slide, ByVal frame As Shape, ByVal source As Shape, ByVal plate As Shape, _
                         ByVal path As String, ByVal uid As String, ByVal material As String, ByVal kind As String, ByVal custom As String, ByVal linkedID As String)
    Dim oldSource As Variant, oldPlate As Variant, oldFrame As Variant, reason As String
    oldSource = Metadata(source)
    oldPlate = Metadata(plate)
    oldFrame = Metadata(frame)
    ' The picture fill is the final write. Never ungroup to refresh a still.
    On Error GoTo Failed
    MarkSource source, uid, material, kind, custom, linkedID
    Stamp plate, "MATERIAL", uid
    StampGroup s, frame, uid
    plate.Fill.UserPicture path
    Exit Sub
Failed:
    reason = Err.Description
    On Error Resume Next
    RestoreTags source, oldSource
    RestoreTags plate, oldPlate
    RestoreTags frame, oldFrame
    On Error GoTo 0
    Reject reason
End Sub

Private Function CommitGlass(ByVal s As Slide, ByVal frame As Shape, ByVal source As Shape, ByVal oldPlate As Shape, _
                             ByVal path As String, ByVal material As String, ByVal kind As String, ByVal custom As String, ByVal linkedID As String) As Shape
    Dim uid As String, fresh As Shape, component As Shape, wasSplit As Boolean, oldName As String
    Dim oldSource As Variant, oldFill As Long, oldLine As Long, reason As String, checkSource As Shape, checkPlate As Shape
    uid = ComponentId(s, frame)
    If frame.Type = msoGroup And kind = "static" Then
        If oldPlate.Type = msoAutoShape Then
            ReplaceStill s, frame, source, oldPlate, path, uid, material, kind, custom, linkedID
            Set CommitGlass = frame
            Exit Function
        End If
    End If
    EnsureFlat frame
    CheckRegroup s, frame, source, oldPlate
    oldFill = source.Fill.Visible
    oldLine = source.Line.Visible
    oldSource = Metadata(source)
    On Error GoTo Failed
    If kind = "static" Then
        Set fresh = s.Shapes.AddShape(msoShapeRectangle, frame.Left, frame.Top, frame.Width, frame.Height)
        fresh.Line.Visible = msoFalse
        fresh.Shadow.Visible = msoFalse
        fresh.Fill.Visible = msoTrue
        fresh.Fill.UserPicture path
        If fresh.Fill.Type <> msoFillPicture Then Reject "Picture fill failed."
    Else
        Set fresh = s.Shapes.AddPicture(path, msoFalse, msoTrue, frame.Left, frame.Top, frame.Width, frame.Height)
    End If
    fresh.Name = "Glass Material " & CStr(fresh.Id)
    Stamp fresh, "MATERIAL", uid
    If frame.Type = msoGroup Then
        oldName = frame.Name
        SplitPair frame, source, oldPlate
        wasSplit = True
    End If
    MarkSource source, uid, material, kind, custom, linkedID
    Set component = JoinPair(s, source, fresh)
    StampGroup s, component, uid
    If oldName = "" Then oldName = "Liquid Glass " & CStr(component.Id)
    component.Name = oldName
    InspectPair component, checkSource, checkPlate
    ' No deletion of the previous image until the new native group validates.
    If Not oldPlate Is Nothing Then oldPlate.Delete
    Set CommitGlass = component
    Exit Function
Failed:
    reason = Err.Description
    On Error Resume Next
    If Not component Is Nothing Then SplitPair component, source, fresh
    If Not fresh Is Nothing Then fresh.Delete
    source.Fill.Visible = oldFill
    source.Line.Visible = oldLine
    RestoreTags source, oldSource
    If wasSplit Then RestorePair s, source, oldPlate, oldName
    On Error GoTo 0
    Reject reason & " If PowerPoint interrupted recovery, use Undo."
End Function

Private Function RemoveComponent(ByVal s As Slide, ByVal frame As Shape) As Shape
    Dim source As Shape, plate As Shape, oldSource As Variant, oldName As String, wasSplit As Boolean, reason As String
    Resolve s, frame, source, plate
    If plate Is Nothing Then Reject "Apply a glass material first."
    EnsureFlat frame
    CheckRegroup s, frame, source, plate
    oldSource = Metadata(source)
    On Error GoTo Failed
    If frame.Type = msoGroup Then
        oldName = frame.Name
        SplitPair frame, source, plate
        wasSplit = True
    End If
    source.Fill.Visible = VisibilityFlag(source.Tags.Item(FILLKEY))
    source.Line.Visible = VisibilityFlag(source.Tags.Item(LINEKEY))
    RestoreTags source, oldSource, True
    plate.Delete
    Set RemoveComponent = source
    Exit Function
Failed:
    reason = Err.Description
    On Error Resume Next
    RestoreTags source, oldSource
    source.Fill.Visible = msoFalse
    source.Line.Visible = msoFalse
    If wasSplit Then RestorePair s, source, plate, oldName
    On Error GoTo 0
    Reject reason & " If PowerPoint interrupted recovery, use Undo."
End Function

Private Sub ReadStudioResult(ByVal fs As Object, ByVal path As String, ByRef material As String, ByRef custom As String, ByRef kind As String)
    Dim stream As Object, checked As String
    Set stream = fs.OpenTextFile(path & ".txt", 1, False, 0)
    material = LCase$(Trim$(stream.ReadLine))
    custom = LCase$(Trim$(stream.ReadLine))
    If Not stream.AtEndOfStream Then kind = LCase$(Trim$(stream.ReadLine))
    stream.Close
    If kind <> "static" And kind <> "fusion" Then Reject "Unknown editor mode."
    If Not IsMaterial(material) Or custom = "" Then Reject "Invalid material returned by the editor."
    checked = MaterialArgs(custom)
End Sub

Private Sub EnsureFlat(ByVal sh As Shape)
    If Abs(sh.Rotation) > 0.01 And Abs(sh.Rotation - 360) > 0.01 Then Reject "Reset rotation before refreshing glass."
End Sub

Private Function Clockwise(ByVal frame As Shape) As Double
    Dim deg As Double
    deg = frame.Rotation
    deg = deg - 360# * Int(deg / 360#)
    If deg > 0.01 And deg < 359.99 Then Clockwise = deg
End Function

Private Sub CheckPageBounds(ByVal frame As Shape, ByVal sw As Double, ByVal shgt As Double)
    Dim angle As Double, dx As Double, dy As Double, cx As Double, cy As Double
    ' Check the unrotated local mask export and the axis-aligned extent of all four corners.
    If frame.Width <= 0 Or frame.Height <= 0 Then Reject "The component is empty."
    If frame.Left < 0 Or frame.Top < 0 Or frame.Left + frame.Width > sw + 0.01 Or frame.Top + frame.Height > shgt + 0.01 Then Reject "Keep the local rectangle inside the slide."
    angle = Clockwise(frame) * (4# * Atn(1#) / 180#)
    If angle = 0 Then Exit Sub
    dx = (Abs(Cos(angle)) * frame.Width + Abs(Sin(angle)) * frame.Height) / 2#
    dy = (Abs(Sin(angle)) * frame.Width + Abs(Cos(angle)) * frame.Height) / 2#
    cx = frame.Left + frame.Width / 2#
    cy = frame.Top + frame.Height / 2#
    If cx - dx < -0.01 Or cy - dy < -0.01 Or cx + dx > sw + 0.01 Or cy + dy > shgt + 0.01 Then Reject "Keep all four rotated corners inside the slide."
End Sub

Private Sub CheckGeometry(ByVal frame As Shape, ByVal source As Shape, ByVal plate As Shape)
    If frame.HorizontalFlip = msoTrue Or frame.VerticalFlip = msoTrue Then Reject "Reset flips before refreshing."
    If frame.Type <> msoGroup Then
        EnsureFlat frame
        Exit Sub
    End If
    If Clockwise(frame) <> 0 Then
        If LCase$(source.Tags.Item(MODE)) <> "static" Or plate.Type <> msoAutoShape Then Reject "Reset rotation before editing an animated component."
    Else
        EnsureFlat source
        EnsureFlat plate
    End If
    If source.HorizontalFlip = msoTrue Or source.VerticalFlip = msoTrue Then Reject "Reset source flips before refreshing."
    If plate.HorizontalFlip = msoTrue Or plate.VerticalFlip = msoTrue Then Reject "Reset material flips before refreshing."
    If Abs(source.Left - plate.Left) > 0.1 Or Abs(source.Top - plate.Top) > 0.1 Or Abs(source.Width - plate.Width) > 0.1 Or Abs(source.Height - plate.Height) > 0.1 Then
        Reject "The source and material no longer align. Restore both layers to the same bounds."
    End If
End Sub

Private Function RenderOne(ByVal s As Slide, ByVal frame As Shape, ByVal material As String, ByVal kind As String, _
                           Optional ByVal custom As String = "", Optional ByVal studio As Boolean = False, Optional ByVal linkedID As String = "") As Shape
    Dim sh As Shape, clone As Slide, dr As SlideRange, plate As Shape, maskPlate As Shape
    Dim flow As Boolean, cleanupError As String, madeTemp As Boolean
    Dim fs As Object, shell As Object, root As String, temp As String, bg As String, output As String, cmd As String
    Dim sw As Double, shgt As Double, renderScale As Double, imgW As Long, imgH As Long
    Dim x As Long, y As Long, w As Long, h As Long, z As Long, i As Long, status As Long
    Dim f As Long, seconds As Double, savedErr As String, maskPath As String, matArgs As String, item As Variant
    Dim maskShape As Shape, unrotated As Shape, optical As Boolean, renderer As String
    On Error GoTo Failed
    Resolve s, frame, sh, plate
    CheckGeometry frame, sh, plate
    If material = "" Then
        material = LCase$(sh.Tags.Item(PRESETKEY))
        custom = LCase$(sh.Tags.Item(MATOPT))
        If studio Or kind = "fusion" Then
            If Not IsMaterial(material) Then
                material = DEFAULT_OPTICAL
                custom = "preset"
            End If
        Else
            If material = "" Then Reject "Apply a glass material first."
            kind = LCase$(sh.Tags.Item(MODE))
        End If
    End If
    If kind <> "static" And kind <> "fusion" And kind <> "flow" Then Reject "Unknown glass mode."
    flow = kind <> "static"
    If flow Then EnsureFlat frame
    optical = IsMaterial(material)
    If kind = "fusion" And Not optical Then Reject "Fusion requires an optical preset."
    If kind = "flow" And optical Then Reject "Flow requires a classic preset."
    If optical Then
        If custom = "" Then custom = "preset"
        matArgs = MaterialArgs(custom)
    Else
        custom = ""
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
    CheckPageBounds frame, sw, shgt
    If flow Or studio Then
        seconds = Val(GetSetting(APPNAME, SECTION, "LoopSeconds", "2"))
        If seconds < 1 Or seconds > 4 Then seconds = 2
    End If
    If flow Then
        If kind = "fusion" Then
            For Each item In Split(LCase$(custom), ";")
                If Left$(Trim$(item), 7) = "period=" Then seconds = Val(Mid$(Trim$(item), 8))
            Next item
        End If
        f = Int(seconds * 12 + 0.5)
    End If
    renderScale = 2.5
    If sw * renderScale > 2400 Then renderScale = 2400 / sw
    If shgt * renderScale > 1600 Then renderScale = 1600 / shgt
    If optical And frame.Width * frame.Height * renderScale * renderScale > 1500000 Then renderScale = Sqr(1500000 / (frame.Width * frame.Height))
    If flow Then
        If frame.Width * frame.Height * renderScale * renderScale > 600000 Then renderScale = Sqr(600000 / (frame.Width * frame.Height))
        If frame.Width * frame.Height * renderScale * renderScale * f > 23600000 Then renderScale = Sqr(23600000 / (f * CDbl(frame.Width) * frame.Height))
    End If
    imgW = CLng(sw * renderScale): imgH = CLng(shgt * renderScale)
    x = CLng(frame.Left * imgW / sw): y = CLng(frame.Top * imgH / shgt)
    w = CLng((frame.Left + frame.Width) * imgW / sw) - x
    h = CLng((frame.Top + frame.Height) * imgH / shgt) - y
    If w < 8 Or h < 8 Then Err.Raise vbObjectError + 23, , "The text box is too small."
    temp = fs.BuildPath(fs.GetSpecialFolder(2).Path, fs.GetTempName)
    fs.CreateFolder temp
    madeTemp = True
    bg = fs.BuildPath(temp, "background.png")
    If flow Then
        output = fs.BuildPath(temp, "glass.gif")
    Else
        output = fs.BuildPath(temp, "glass.png")
    End If
    z = TopIndex(s, frame)
    ' Only lower layers are exported. The old legacy image is excluded as well.
    Set dr = s.Duplicate
    Set clone = dr(1)
    If Clockwise(frame) <> 0 Then
        ' Child Rotation can include the parent's angle. Validate local angles on the disposable copy.
        Set unrotated = clone.Shapes(z)
        unrotated.Rotation = 0
        EnsureFlat unrotated
        InspectPair unrotated, maskShape, maskPlate
        CheckGeometry unrotated, maskShape, maskPlate
    End If
    For i = clone.Shapes.Count To z Step -1
        clone.Shapes(i).Delete
    Next i
    If frame.Type <> msoGroup And Not plate Is Nothing Then clone.Shapes(TopIndex(s, plate)).Delete
    clone.Export bg, "PNG", imgW, imgH
    clone.Delete
    Set clone = Nothing
    If optical And sh.Type <> msoTextBox Then
        Set dr = s.Duplicate: Set clone = dr(1)
        For i = clone.Shapes.Count To 1 Step -1
            If i <> z Then clone.Shapes(i).Delete
        Next i
        If frame.Type = msoGroup Then
            ' Only the disposable copy is unrotated, never the live group.
            If Clockwise(frame) <> 0 Then clone.Shapes(1).Rotation = 0
            InspectPair clone.Shapes(1), maskShape, maskPlate
            maskPlate.Visible = msoFalse
        Else
            Set maskShape = clone.Shapes(1)
        End If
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
    If kind = "fusion" Then renderer = "\src\animation.py"
    If studio Then renderer = "\src\studio.py"
    cmd = Q(root & "\.venv\Scripts\python.exe") & " " & Q(root & renderer) & " " & Q(bg) & " " & Q(output)
    cmd = cmd & " " & CStr(x) & " " & CStr(y) & " " & CStr(w) & " " & CStr(h) & " --preset " & material
    If Clockwise(frame) <> 0 Then cmd = cmd & " --rotation " & Trim$(Str$(Clockwise(frame)))
    If optical Then
        cmd = cmd & matArgs
        If maskPath <> "" Then cmd = cmd & " --mask " & Q(maskPath)
    Else
        cmd = cmd & OptionArg("Strength", "--strength", "1", 0, 2)
        cmd = cmd & OptionArg("Radius", "--radius", "auto", 0, 0.5)
        cmd = cmd & OptionArg("Blur", "--blur", "auto", 0, 24)
        cmd = cmd & OptionArg("Tint", "--tint", "auto", 0, 0.65)
    End If
    If studio Then
        cmd = cmd & " --loop " & Trim$(Str$(seconds))
        If LCase$(sh.Tags.Item(MODE)) = "fusion" Then cmd = cmd & " --initial-mode fusion"
    End If
    If flow Then
        If w * CDbl(h) * f > 24000000 Then Reject "Animation too large. Reduce the shape size."
        If f < 8 Then Err.Raise vbObjectError + 24, , "Text box is too large for flow animation."
        cmd = cmd & " --frames " & CStr(f) & " --fps 12"
        If kind = "fusion" Then cmd = cmd & " --fit-period"
    End If
    Set shell = CreateObject("WScript.Shell")
    status = shell.Run(cmd, 0, True)
    If studio And status = 0 Then
        If Not fs.FileExists(output & ".txt") Then GoTo CleanUp
        ReadStudioResult fs, output, material, custom, kind
        If kind = "fusion" Then
            Set RenderOne = RenderOne(s, frame, material, kind, custom, False)
            GoTo CleanUp
        End If
    End If
    If status <> 0 Or Not fs.FileExists(output) Then Reject "Renderer failed (code " & CStr(status) & ")."
    If fs.GetFile(output).Size = 0 Then Reject "Renderer returned an empty image."
    Set RenderOne = CommitGlass(s, frame, sh, plate, output, material, kind, custom, linkedID)
CleanUp:
    On Error Resume Next
    If Not clone Is Nothing Then
        Err.Clear
        clone.Delete
        If Err.Number <> 0 Then cleanupError = " A temporary slide could not be deleted."
    End If
    If madeTemp Then
        If fs.FolderExists(temp) Then fs.DeleteFolder temp, True
    End If
    On Error GoTo 0
    If savedErr <> "" Or cleanupError <> "" Then Reject savedErr & cleanupError
    Exit Function
Failed:
    savedErr = Err.Description
    Resume CleanUp
End Function

Private Sub RestoreView(ByVal s As Slide, ByVal result As Collection)
    Dim sh As Shape, first As Boolean
    On Error Resume Next
    ActiveWindow.View.GotoSlide s.SlideIndex
    first = True
    For Each sh In result
        sh.Select first
        first = False
    Next sh
End Sub

Private Sub ApplyGlass(ByVal material As String, ByVal kind As String, Optional ByVal custom As String = "", Optional ByVal studio As Boolean = False, Optional ByVal linkedID As String = "")
    Dim s As Slide, targets As Collection, frame As Shape, updated As Shape, result As New Collection, reason As String
    On Error GoTo Failed
    Set s = CurrentSlide()
    Set targets = SelectionTargets()
    If studio And targets.Count > 1 Then Reject "Open the editor for one component at a time."
    Application.StartNewUndoEntry
    For Each frame In targets
        If kind = "remove" Then
            Set updated = RemoveComponent(s, frame)
        Else
            Set updated = RenderOne(s, frame, material, kind, custom, studio, linkedID)
        End If
        If updated Is Nothing Then
            result.Add frame
        Else
            result.Add updated
        End If
    Next frame
    RestoreView s, result
    Exit Sub
Failed:
    reason = Err.Description
    On Error Resume Next
    If Not frame Is Nothing Then result.Add frame
    If Not s Is Nothing Then RestoreView s, result
    MsgBox reason, vbExclamation, "Liquid Glass"
End Sub

Private Function PageTargets(ByVal s As Slide) As Collection
    Dim targets As New Collection, sh As Shape, i As Long
    ' Snapshot object references, not indices. Replacing GIF groups changes IDs.
    For i = 1 To s.Shapes.Count
        Set sh = s.Shapes(i)
        If sh.Tags.Item(ROLEKEY) = "GROUP" Or sh.Tags.Item(MODE) <> "" Then targets.Add sh
    Next i
    Set PageTargets = targets
End Function

Private Sub RefreshSlides(ByVal whole As Boolean, Optional ByVal paste As Boolean = False)
    Dim origin As Slide, s As Slide, targets As Collection, frame As Shape, refreshed As Shape
    Dim first As Long, last As Long, i As Long, done As Long, problem As String
    On Error GoTo Failed
    Set origin = CurrentSlide()
    first = origin.SlideIndex: last = first
    If whole Then first = 1: last = ActivePresentation.Slides.Count
    Application.StartNewUndoEntry
    For i = first To last
        Set s = ActivePresentation.Slides(i)
        Set targets = PageTargets(s)
        For Each frame In targets
            If paste Then
                Set refreshed = RenderOne(s, frame, copiedPreset, copiedMode, copiedOptions)
            Else
                Set refreshed = RenderOne(s, frame, "", "")
            End If
            done = done + 1
        Next frame
    Next i
    ActiveWindow.View.GotoSlide origin.SlideIndex
    MsgBox "Refreshed " & CStr(done) & " glass components.", vbInformation, "Liquid Glass"
    Exit Sub
Failed:
    problem = Err.Description
    On Error Resume Next
    ActiveWindow.View.GotoSlide origin.SlideIndex
    MsgBox "Refreshed " & CStr(done) & ". Stopped at slide " & CStr(i) & ". " & problem, vbExclamation, "Liquid Glass"
End Sub

Public Sub LGRefreshPage(control As IRibbonControl)
    RefreshSlides False
End Sub
Public Sub LGRefreshAll(control As IRibbonControl)
    RefreshSlides True
End Sub
Public Sub LGRefresh(control As IRibbonControl)
    ApplyGlass "", ""
End Sub
Public Sub LGRemove(control As IRibbonControl)
    ApplyGlass "", "remove"
End Sub
Public Sub LGFusion(control As IRibbonControl)
    ApplyGlass "", "fusion"
End Sub
Private Function MinOf(ByVal a As Double, ByVal b As Double) As Double
    If a < b Then MinOf = a Else MinOf = b
End Function
Private Function MaxOf(ByVal a As Double, ByVal b As Double) As Double
    If a > b Then MaxOf = a Else MaxOf = b
End Function

Private Function PairSource(ByVal s As Slide, ByVal frame As Shape) As Shape
    Dim source As Shape, plate As Shape
    If frame.Type <> msoGroup Then Reject "Choose two existing glass groups."
    Resolve s, frame, source, plate
    EnsureFlat frame
    CheckGeometry frame, source, plate
    CheckPageBounds frame, ActivePresentation.PageSetup.SlideWidth, ActivePresentation.PageSetup.SlideHeight
    CheckRegroup s, frame, source, plate
    If LCase$(source.Tags.Item(MODE)) <> "static" Or plate.Type <> msoAutoShape Then Reject "Both components must be stills."
    If frame.Visible <> msoTrue Or source.Visible <> msoTrue Or plate.Visible <> msoTrue Then Reject "Show both cards and their members first."
    If source.Fill.Visible <> msoFalse Then Reject "Hide the source text fill so the pair is visible."
    If source.Type <> msoTextBox Or Not IsMaterial(LCase$(source.Tags.Item(PRESETKEY))) Then Reject "Use two text boxes with optical presets."
    Set PairSource = source
End Function

Private Function PairPixels(ByVal frame As Shape, ByVal sx As Double, ByVal sy As Double) As Variant
    Dim x As Long, y As Long, w As Long, h As Long
    x = CLng(frame.Left * sx)
    y = CLng(frame.Top * sy)
    w = CLng((frame.Left + frame.Width) * sx) - x
    h = CLng((frame.Top + frame.Height) * sy) - y
    If w < 8 Or h < 8 Then Reject "Make both cards larger."
    PairPixels = Array(x, y, w, h)
End Function

Private Function PairArguments(ByVal box As Variant) As String
    PairArguments = CStr(box(0)) & " " & CStr(box(1)) & " " & CStr(box(2)) & " " & CStr(box(3))
End Function

Private Sub CheckSpacing(ByVal a As Variant, ByVal b As Variant)
    Dim dx As Long, dy As Long, shortW As Long, shortH As Long, maxGap As Double
    dx = MinOf(a(0) + a(2), b(0) + b(2)) - MaxOf(a(0), b(0))
    dy = MinOf(a(1) + a(3), b(1) + b(3)) - MaxOf(a(1), b(1))
    shortW = MinOf(a(2), b(2))
    shortH = MinOf(a(3), b(3))
    maxGap = 1.5 * MinOf(shortW, shortH)
    If dx < 0 And -dx <= maxGap And dy * 2 >= shortH Then Exit Sub
    If dy < 0 And -dy <= maxGap And dx * 2 >= shortW Then Exit Sub
    Reject "Align the cards horizontally or vertically. Leave a small gap without overlapping."
End Sub

Private Function ExtractText(ByVal copyGroup As Shape) As Shape
    Dim source As Shape, plate As Shape, oldTags As Variant
    InspectPair copyGroup, source, plate
    SplitPair copyGroup, source, plate
    oldTags = Metadata(source)
    RestoreTags source, oldTags, True
    plate.Delete
    Set ExtractText = source
End Function

Private Function CreatePairPage(ByVal origin As Slide, ByVal lower As Shape, ByVal upper As Shape) As Slide
    Dim lo As Shape, hi As Shape, result As Shape, image As Shape, tmpSlide As Slide, copyRange As SlideRange
    Dim firstText As String, lastText As String
    Dim fs As Object, shell As Object, root As String, temp As String, bg As String, output As String, cmd As String
    Dim sw As Double, shgt As Double, px As Double, py As Double, pw As Double, ph As Double, factor As Double
    Dim iw As Long, ih As Long, a As Variant, b As Variant, preset As String, parameters As String
    Dim z As Long, i As Long, madeTemp As Boolean, problem As String
    On Error GoTo Failed
    Set lo = PairSource(origin, lower)
    Set hi = PairSource(origin, upper)
    firstText = lo.TextFrame.TextRange.Text
    lastText = hi.TextFrame.TextRange.Text
    z = TopIndex(origin, lower)
    If TopIndex(origin, upper) <> z + 1 Then Reject "Choose consecutive layers in the Selection Pane."
    preset = LCase$(lo.Tags.Item(PRESETKEY))
    parameters = MaterialArgs(LCase$(lo.Tags.Item(MATOPT)))
    sw = ActivePresentation.PageSetup.SlideWidth
    shgt = ActivePresentation.PageSetup.SlideHeight
    px = MinOf(lower.Left, upper.Left)
    py = MinOf(lower.Top, upper.Top)
    pw = MaxOf(lower.Left + lower.Width, upper.Left + upper.Width) - px
    ph = MaxOf(lower.Top + lower.Height, upper.Top + upper.Height) - py
    factor = MinOf(2.5, MinOf(2400 / sw, 1600 / shgt))
    factor = MinOf(factor, Sqr(420000# / (pw * ph)))
    iw = CLng(sw * factor)
    ih = CLng(shgt * factor)
    a = PairPixels(lower, iw / sw, ih / shgt)
    b = PairPixels(upper, iw / sw, ih / shgt)
    CheckSpacing a, b
    root = GetSetting(APPNAME, SECTION, "InstallRoot", "")
    Set fs = CreateObject("Scripting.FileSystemObject")
    If root = "" Or Not fs.FileExists(root & "\src\pair.py") Then Reject "Install the matching renderer first."
    temp = fs.BuildPath(fs.GetSpecialFolder(2).Path, fs.GetTempName)
    fs.CreateFolder temp
    madeTemp = True
    bg = fs.BuildPath(temp, "background.png")
    output = fs.BuildPath(temp, "pair.gif")
    Application.StartNewUndoEntry
    ' Use a separate snapshot for the shared optical surface.
    Set copyRange = origin.Duplicate
    Set tmpSlide = copyRange(1)
    For i = tmpSlide.Shapes.Count To z Step -1
        tmpSlide.Shapes(i).Delete
    Next i
    tmpSlide.Export bg, "PNG", iw, ih
    tmpSlide.Delete
    Set tmpSlide = Nothing
    cmd = Q(root & "\.venv\Scripts\python.exe") & " " & Q(root & "\src\pair.py") & " " & Q(bg) & " " & Q(output)
    cmd = cmd & " " & PairArguments(a) & " --second " & PairArguments(b) & " --preset " & preset & parameters
    Set shell = CreateObject("WScript.Shell")
    If shell.Run(cmd, 0, True) <> 0 Then Reject "Pair rendering failed. The original slide is unchanged."
    If Not fs.FileExists(output) Then Reject "Pair animation missing."
    If fs.GetFile(output).Size = 0 Then Reject "Empty pair animation."
    ' Build only on the duplicate. Split the upper group first to preserve z.
    Set copyRange = origin.Duplicate
    Set tmpSlide = copyRange(1)
    If tmpSlide.SlideIndex <> origin.SlideIndex + 1 Then Reject "Cannot place the derived slide."
    Set hi = ExtractText(tmpSlide.Shapes(z + 1))
    Set lo = ExtractText(tmpSlide.Shapes(z))
    If Abs(lo.Left - lower.Left) > 0.1 Or Abs(lo.Top - lower.Top) > 0.1 Or Abs(hi.Left - upper.Left) > 0.1 Or Abs(hi.Top - upper.Top) > 0.1 Then Reject "Pair text moved."
    If lo.TextFrame.TextRange.Text <> firstText Or hi.TextFrame.TextRange.Text <> lastText Then Reject "Pair text changed."
    Set image = tmpSlide.Shapes.AddPicture(output, msoFalse, msoTrue, px, py, pw, ph)
    image.Name = "LIULI Pair Surface " & CStr(image.Id)
    For i = 1 To tmpSlide.Shapes.Count
        If TopIndex(tmpSlide, image) = z Then Exit For
        image.ZOrder msoSendBackward
    Next i
    If TopIndex(tmpSlide, image) <> z Or TopIndex(tmpSlide, lo) <> z + 1 Or TopIndex(tmpSlide, hi) <> z + 2 Then Reject "Unexpected text layer order."
    Set result = tmpSlide.Shapes.Range(Array(z, z + 1, z + 2)).Group
    If TopIndex(tmpSlide, result) <> z Or result.GroupItems.Count <> 3 Or tmpSlide.Shapes.Count <> origin.Shapes.Count - 1 Then Reject "Pair group failed."
    If result.GroupItems(1).Type <> msoPicture Or result.GroupItems(2).Type <> msoTextBox Or result.GroupItems(3).Type <> msoTextBox Then Reject "The pair must keep two editable text boxes."
    result.Name = "LIULI Pair " & CStr(result.Id)
    Set CreatePairPage = tmpSlide
    Set tmpSlide = Nothing
CleanUp:
    On Error Resume Next
    If Not tmpSlide Is Nothing Then
        Err.Clear
        tmpSlide.Delete
        If Err.Number <> 0 Then problem = problem & " Remove the unfinished copy."
    End If
    If madeTemp Then fs.DeleteFolder temp, True
    On Error GoTo 0
    If problem <> "" Then Reject problem
    Exit Function
Failed:
    problem = Err.Description
    Resume CleanUp
End Function

Public Sub LGPair(control As IRibbonControl)
    Dim origin As Slide, nextPage As Slide, targets As Collection, z As Long
    On Error GoTo Failed
    Set origin = CurrentSlide()
    Set targets = SelectionTargets()
    If targets.Count <> 2 Then Reject "Select two neighboring static glass cards."
    z = TopIndex(origin, targets(1))
    Set nextPage = CreatePairPage(origin, targets(1), targets(2))
    ActiveWindow.View.GotoSlide nextPage.SlideIndex
    nextPage.Shapes(z).Select
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub

Public Sub LGStudio(control As IRibbonControl)
    ApplyGlass "", "static", "", True
End Sub
Public Sub LGQuickPreset(control As IRibbonControl)
    If IsMaterial(control.Tag) Then ApplyGlass control.Tag, "static"
End Sub
Public Sub LGCopyStyle(control As IRibbonControl)
    On Error GoTo Failed
    Dim s As Slide, sh As Shape
    copiedPreset = ""
    copiedStyleID = ""
    Set copiedDoc = Nothing
    Set sh = SelectedSource(s)
    If sh.Tags.Item(MODE) = "" Then Reject "Select a glass component first."
    If LCase$(sh.Tags.Item(MODE)) = "static" Then copiedStyleID = StyleID(sh)
    Set copiedDoc = ActivePresentation
    copiedPreset = LCase$(sh.Tags.Item(PRESETKEY))
    copiedMode = LCase$(sh.Tags.Item(MODE))
    copiedOptions = LCase$(sh.Tags.Item(MATOPT))
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub
Public Sub LGPasteStyle(control As IRibbonControl)
    Dim linkedID As String
    If copiedPreset = "" Then
        MsgBox "Copy a glass style first.", vbInformation, "Liquid Glass"
    Else
        If copiedDoc Is ActivePresentation Then linkedID = copiedStyleID
        ApplyGlass copiedPreset, copiedMode, copiedOptions, False, linkedID
    End If
End Sub

Public Sub LGStylePage(control As IRibbonControl)
    If copiedPreset = "" Then
        MsgBox "Copy a glass style first.", vbInformation, "Liquid Glass"
    Else
        RefreshSlides False, True
    End If
End Sub

Private Function StyleID(ByVal source As Shape) As String
    Dim value As String
    value = UCase$(source.Tags.Item(STYLEKEY))
    If value <> "" Then
        If Len(value) <> 32 Or value Like "*[!0-9A-F]*" Then Reject "Invalid style ID. Unlink this component first."
    End If
    StyleID = value
End Function

Private Sub SetStyleLinks(ByVal s As Slide, ByVal targets As Collection, ByVal attach As Boolean)
    Dim frame As Shape, source As Shape, plate As Shape, members As New Collection, old As New Collection
    Dim id As String, chosen As String, i As Long, affected As Long, reason As String
    ' Validate the complete selection before mutating even one member.
    For Each frame In targets
        Resolve s, frame, source, plate
        If frame.Type <> msoGroup Then Reject "Select existing glass components."
        If attach Then
            If LCase$(source.Tags.Item(MODE)) <> "static" Or plate.Type <> msoAutoShape Then Reject "Only static groups can join a style."
            id = StyleID(source)
            If id <> "" Then
                If chosen <> "" And chosen <> id Then Reject "The selection contains different styles. Unlink the groups to be moved first."
                chosen = id
            End If
        End If
        members.Add source
        old.Add CStr(source.Tags.Item(STYLEKEY))
    Next frame
    If attach And chosen = "" Then chosen = NewInstance()
    Application.StartNewUndoEntry
    On Error GoTo Failed
    For i = 1 To members.Count
        affected = i
        WriteTag members(i), STYLEKEY, chosen
    Next i
    Exit Sub
Failed:
    reason = Err.Description
    On Error Resume Next
    For i = affected To 1 Step -1
        WriteTag members(i), STYLEKEY, CStr(old(i))
    Next i
    On Error GoTo 0
    Reject reason & " Check your selection and use Undo if needed."
End Sub

Private Sub LinkSelection(ByVal attach As Boolean)
    Dim s As Slide, targets As Collection
    On Error GoTo Failed
    Set s = CurrentSlide()
    Set targets = SelectionTargets()
    SetStyleLinks s, targets, attach
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub

Public Sub LGLinkStyle(control As IRibbonControl)
    LinkSelection True
End Sub
Public Sub LGUnlinkStyle(control As IRibbonControl)
    LinkSelection False
End Sub

Private Function WithLocalBacking(ByVal preset As String, ByVal theme As String, ByVal localSettings As String) As String
    Dim item As Variant, pair As Variant, ink As String, merged As String, checked As String
    ' Explicit zero and absent values stay local, as do light and dark backings.
    checked = MaterialArgs(localSettings)
    If localSettings <> "" And LCase$(localSettings) <> "preset" Then
        For Each item In Split(LCase$(localSettings), ";")
            pair = Split(Trim$(item), "=")
            If Trim$(pair(0)) = "readable" Then ink = Trim$(pair(1))
        Next item
    End If
    If Not IsMaterial(preset) Then
        If preset <> "clear" And preset <> "frost" And preset <> "blue" Then Reject "Unknown linked material."
        If ink = "1" Or ink = "2" Then Reject "A linked component needs a reading backing. Choose an optical preset or unlink it."
        Exit Function
    End If
    checked = MaterialArgs(theme)
    If theme <> "" And LCase$(theme) <> "preset" Then
        For Each item In Split(LCase$(theme), ";")
            pair = Split(Trim$(item), "=")
            If Trim$(pair(0)) <> "readable" Then merged = merged & Trim$(item) & ";"
        Next item
    End If
    If ink <> "" Then merged = merged & "readable=" & ink & ";"
    If merged = "" Then merged = "preset;"
    merged = Left$(merged, Len(merged) - 1)
    checked = MaterialArgs(merged)
    WithLocalBacking = merged
End Function

Private Function IsLinkedStill(ByVal frame As Shape, ByVal id As String) As Boolean
    Dim member As Shape
    If frame.Type <> msoGroup Then Exit Function
    If frame.Tags.Item(ROLEKEY) <> "GROUP" Then Exit Function
    For Each member In frame.GroupItems
        If UCase$(member.Tags.Item(STYLEKEY)) = id And LCase$(member.Tags.Item(MODE)) = "static" Then
            IsLinkedStill = True
            Exit Function
        End If
    Next member
End Function

Private Function SyncLinked(ByVal origin As Slide, ByVal masterFrame As Shape) As Long
    Dim source As Shape, plate As Shape, frame As Shape, page As Slide, target As Shape, refreshed As Shape
    Dim pages As New Collection, targets As New Collection, settings As New Collection, tmp As Collection
    Dim preset As String, parameters As String, id As String, i As Long, reason As String, deck As Presentation
    Set deck = ActivePresentation
    Resolve origin, masterFrame, source, plate
    If masterFrame.Type <> msoGroup Or LCase$(source.Tags.Item(MODE)) <> "static" Then Reject "Select a linked static component."
    id = StyleID(source)
    If id = "" Then Reject "Link a style first."
    preset = LCase$(source.Tags.Item(PRESETKEY))
    parameters = LCase$(source.Tags.Item(MATOPT))
    ' The preset is captured once. Resolve each page in z-order, including the
    ' origin itself if lower members can change the background it refracts.
    For Each page In deck.Slides
        Set tmp = PageTargets(page)
        For Each frame In tmp
            If IsLinkedStill(frame, id) Then
                Resolve page, frame, target, plate
                If StyleID(target) <> id Or plate.Type <> msoAutoShape Then Reject "Damaged linked component."
                CheckGeometry frame, target, plate
                CheckPageBounds frame, deck.PageSetup.SlideWidth, deck.PageSetup.SlideHeight
                If Not IsMaterial(preset) Then
                    If target.Type = msoFreeform Then Reject "Use an optical preset for custom shapes."
                    If target.Type = msoAutoShape Then
                        If target.AutoShapeType <> msoShapeRectangle And target.AutoShapeType <> msoShapeRoundedRectangle Then Reject "Use an optical preset for non-rectangles."
                    End If
                End If
                settings.Add WithLocalBacking(preset, parameters, target.Tags.Item(MATOPT))
                pages.Add page
                targets.Add frame
            End If
        Next frame
    Next page
    If targets.Count < 2 Then Reject "No other linked static component. Copy this group or link another first."
    Application.StartNewUndoEntry
    On Error GoTo Failed
    For i = 1 To targets.Count
        If Not ActivePresentation Is deck Then Reject "The active presentation changed."
        Set page = pages(i)
        Set frame = targets(i)
        Resolve page, frame, target, plate
        If StyleID(target) <> id Or LCase$(target.Tags.Item(MODE)) <> "static" Then Reject "A linked component changed."
        Set refreshed = RenderOne(page, frame, preset, "static", CStr(settings(i)))
    Next i
    SyncLinked = targets.Count
    Exit Function
Failed:
    reason = Err.Description
    On Error GoTo 0
    Reject "Synchronized " & CStr(i - 1) & " of " & CStr(targets.Count) & ". " & reason
End Function

Public Sub LGSyncStyle(control As IRibbonControl)
    Dim origin As Slide, frame As Shape, original As New Collection, done As Long, reason As String
    On Error GoTo Failed
    GetSelection origin, frame
    original.Add frame
    done = SyncLinked(origin, frame)
    RestoreView origin, original
    Exit Sub
Failed:
    reason = Err.Description
    If Not origin Is Nothing Then RestoreView origin, original
    MsgBox reason, vbExclamation, "Liquid Glass"
End Sub

Private Function BackingMode(ByVal sh As Shape) As String
    Dim run As TextRange, glyph As TextRange, i As Long, ink As Long, luma As Double
    If sh.HasTextFrame = msoTrue Then
        Set run = sh.TextFrame.TextRange
        For i = 1 To run.Length
            Set glyph = run.Characters(i, 1)
            If AscW(glyph.Text) > 32 Or AscW(glyph.Text) < 0 Then
                ink = glyph.Font.Color.RGB
                luma = (ink And 255) * 0.2126 + ((ink \ 256) And 255) * 0.7152 + ((ink \ 65536) And 255) * 0.0722
                BackingMode = IIf(luma < 128, "1", "2")
                Exit Function
            End If
        Next i
    End If
    Reject "Enter text in the source shape first."
End Function

Public Sub LGReadable(control As IRibbonControl)
    On Error GoTo Failed
    Dim s As Slide, sh As Shape, p As String, kind As String, options As String, custom As String
    Dim item As Variant, pair As Variant, enabled As Boolean
    Set sh = SelectedSource(s)
    p = LCase$(sh.Tags.Item(PRESETKEY))
    kind = LCase$(sh.Tags.Item(MODE))
    If IsMaterial(p) Then
        options = LCase$(sh.Tags.Item(MATOPT))
    Else
        p = DEFAULT_OPTICAL
        kind = "static"
    End If
    If options <> "" And options <> "preset" Then
        For Each item In Split(options, ";")
            pair = Split(CStr(item), "=")
            If UBound(pair) <> 1 Then Reject "Invalid material settings."
            If Trim$(pair(0)) = "readable" Then
                enabled = Val(pair(1)) > 0
            Else
                custom = custom & item & ";"
            End If
        Next item
    End If
    If enabled Then
        custom = custom & "readable=0"
    Else
        custom = custom & "readable=" & BackingMode(sh)
    End If
    ApplyGlass p, kind, custom
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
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
Public Sub LGAscend(control As IRibbonControl)
    AddNativeEffect msoAnimEffectAscend
End Sub
Public Sub LGWipe(control As IRibbonControl)
    AddNativeEffect msoAnimEffectWipe
End Sub
Public Sub LGExpand(control As IRibbonControl)
    AddNativeEffect msoAnimEffectExpand
End Sub
Public Sub LGCascade(control As IRibbonControl)
    AddNativeEffect msoAnimEffectAscend, True
End Sub

Private Sub AddNativeEffect(ByVal kind As MsoAnimEffect, Optional ByVal cascade As Boolean = False)
    Dim s As Slide, targets As Collection
    On Error GoTo Failed
    Set s = CurrentSlide()
    Set targets = SelectionTargets()
    AnimateGroup s, targets, kind, cascade
    Exit Sub
Failed:
    MsgBox Err.Description, vbExclamation, "Liquid Glass"
End Sub

Private Function ComesFirst(ByVal a As Shape, ByVal b As Shape) As Boolean
    If a.Left <> b.Left Then
        ComesFirst = a.Left < b.Left
    ElseIf a.Top <> b.Top Then
        ComesFirst = a.Top < b.Top
    Else
        ComesFirst = a.ZOrderPosition < b.ZOrderPosition
    End If
End Function

' A pair is a finished illustration. Recognize it only at the animation entry
' point, never as a refreshable component or as a source of linked styles.
Private Function HasGlassData(ByVal sh As Shape) As Boolean
    Dim pair As Variant, data As Variant
    If sh.Tags.Item(OWNER) <> "" Then HasGlassData = True: Exit Function
    data = Metadata(sh)
    For Each pair In data
        If CStr(pair(1)) <> "" Then HasGlassData = True: Exit Function
    Next pair
End Function

Private Function PairAnimationTarget(ByVal s As Slide, ByVal frame As Shape) As Boolean
    Const prefix As String = "LIULI Pair"
    Dim suffix As String, member As Shape
    If frame.Type <> msoGroup Or frame.Child = msoTrue Then Exit Function
    If TopIndex(s, frame) = 0 Then Exit Function
    If frame.Name <> prefix Then
        If Left$(frame.Name, Len(prefix) + 1) <> prefix & " " Then Exit Function
        suffix = Mid$(frame.Name, Len(prefix) + 2)
        If suffix = "" Or suffix Like "*[!0-9]*" Then Exit Function
    End If
    If frame.GroupItems.Count <> 3 Or HasGlassData(frame) Then Exit Function
    If frame.GroupItems(1).Type <> msoPicture Then Exit Function
    If frame.GroupItems(2).Type <> msoTextBox Or frame.GroupItems(3).Type <> msoTextBox Then Exit Function
    For Each member In frame.GroupItems
        If HasGlassData(member) Then Exit Function
    Next member
    PairAnimationTarget = True
End Function

Private Function OrderedFrames(ByVal s As Slide, ByVal targets As Collection, ByVal cascade As Boolean) As Collection
    Dim frame As Shape, source As Shape, plate As Shape, ordered As New Collection, i As Long
    If cascade Then
        If targets.Count < 2 Then Reject "Select at least two glass groups for staggered entrance."
    Else
        If targets.Count <> 1 Then Reject "Select one glass group, or use the staggered entrance for several."
    End If
    For Each frame In targets
        If Not PairAnimationTarget(s, frame) Then
            Resolve s, frame, source, plate
            If frame.Type <> msoGroup Then Reject "Apply or refresh glass to create a native group first."
        End If
        For i = 1 To ordered.Count
            If ComesFirst(frame, ordered(i)) Then Exit For
        Next i
        If i > ordered.Count Then
            ordered.Add frame
        Else
            ordered.Add frame, Before:=i
        End If
    Next frame
    Set OrderedFrames = ordered
End Function

' Check readbacks on the actual timeline. A host can return success while
' substituting an effect or retaining a much larger default scale.
Private Sub Breathe(ByVal fx As Effect, ByVal configure As Boolean)
    Dim bh As AnimationBehavior, found As Boolean
    For Each bh In fx.Behaviors
        If bh.Type = msoAnimTypeScale Then
            If found Then Reject "Ambiguous scale behaviors."
            found = True
            With bh.ScaleEffect
                If configure Then
                    .FromX = 100: .FromY = 100
                    .ToX = 104: .ToY = 104
                End If
                If Abs(.FromX - 100) > 0.01 Or Abs(.FromY - 100) > 0.01 Or Abs(.ToX - 104) > 0.01 Or Abs(.ToY - 104) > 0.01 Then Reject "PowerPoint did not retain 100%-104% scaling."
            End With
        End If
    Next bh
    If Not found Then Reject "This version cannot set the breathing scale safely."
End Sub

Private Sub VerifyEffect(ByVal fx As Effect, ByVal frame As Shape, ByVal kind As MsoAnimEffect, ByVal dur As Double, ByVal offset As Long)
    Dim trigger As MsoAnimTriggerType
    trigger = msoAnimTriggerOnPageClick
    If offset > 0 Then trigger = msoAnimTriggerWithPrevious
    If fx.Shape.Id <> frame.Id Or fx.EffectType <> kind Then Reject "PowerPoint changed the animation or its target."
    If fx.Timing.TriggerType <> trigger Or Abs(fx.Timing.Duration - dur) > 0.005 Then Reject "PowerPoint changed the animation timing."
    If Abs(fx.Timing.TriggerDelayTime - MinOf(1.2, 0.12 * offset)) > 0.005 Then Reject "PowerPoint changed the animation delay."
    If kind = msoAnimEffectWipe Then
        If fx.EffectParameters.Direction <> msoAnimDirectionRight Then Reject "PowerPoint changed the wipe direction."
    ElseIf kind = msoAnimEffectGrowShrink Then
        If fx.Timing.AutoReverse <> msoTrue Then Reject "PowerPoint did not retain auto-reverse."
        Breathe fx, False
    End If
End Sub

Private Sub RemoveUnreturnedEffect(ByVal seq As Sequence, ByVal existing As Collection, ByVal frame As Shape, ByVal kind As MsoAnimEffect)
    ' Some COM implementations can append before raising an error. Only remove
    ' a single matching tail after confirming that all earlier IDs stayed put.
    Dim i As Long, prior As Effect, tail As Effect
    If seq.Count <> existing.Count + 1 Then Exit Sub
    For i = 1 To existing.Count
        Set prior = existing(i)
        If prior.Index <> i Then Exit Sub
        If Not (prior Is seq(i)) Then Exit Sub
    Next i
    Set tail = seq(seq.Count)
    If tail.Shape.Id = frame.Id And tail.EffectType = kind Then tail.Delete
End Sub

Private Sub AnimateGroup(ByVal s As Slide, ByVal targets As Collection, ByVal kind As MsoAnimEffect, Optional ByVal cascade As Boolean = False)
    Dim ordered As Collection, frame As Shape, seq As Sequence, fx As Effect, trigger As MsoAnimTriggerType
    Dim dur As Double, message As String, initial As Long, i As Long
    Dim added As New Collection, existing As New Collection, prior As Effect
    Set ordered = OrderedFrames(s, targets, cascade)
    dur = Val(GetSetting(APPNAME, SECTION, "Duration", "0.65"))
    If dur < 0.1 Or dur > 10 Then dur = 0.65
    Application.StartNewUndoEntry
    Set seq = s.TimeLine.MainSequence
    initial = seq.Count
    For i = 1 To initial
        existing.Add seq(i)
    Next i
    On Error GoTo Failed
    For i = 1 To ordered.Count
        Set frame = ordered(i)
        trigger = msoAnimTriggerOnPageClick
        If i > 1 Then trigger = msoAnimTriggerWithPrevious
        ' AddEffect appends by default. Never rebuild existing user effects.
        Set fx = seq.AddEffect(Shape:=frame, effectId:=kind, trigger:=trigger)
        If seq.Count <> initial + i Then Reject "PowerPoint did not add one effect."
        For Each prior In existing
            If fx Is prior Then Reject "PowerPoint returned an existing effect."
        Next prior
        added.Add fx
        If fx.Index <> initial + i Then Reject "PowerPoint inserted the effect out of order."
        If fx.Shape.Id <> frame.Id Or fx.EffectType <> kind Then Reject "Unexpected animation result."
        Set fx = seq(initial + i)
        If fx.Shape.Id <> frame.Id Or fx.EffectType <> kind Then Reject "Unsupported effect or unsafe target."
        If kind = msoAnimEffectWipe Then
            fx.EffectParameters.Direction = msoAnimDirectionRight
        ElseIf kind = msoAnimEffectGrowShrink Then
            Breathe fx, True
            fx.Timing.AutoReverse = msoTrue
        End If
        fx.Timing.Duration = dur
        fx.Timing.TriggerDelayTime = MinOf(1.2, 0.12 * (i - 1))
    Next i
    ' Some hosts revise earlier timing when another effect is appended.
    For i = 1 To ordered.Count
        VerifyEffect seq(initial + i), ordered(i), kind, dur, i - 1
    Next i
    Exit Sub
Failed:
    message = Err.Description
    On Error Resume Next
    ' Roll back only references returned by this operation, even if a host
    ' inserted the new effect in the middle of an existing animation list.
    For i = added.Count To 1 Step -1
        added(i).Delete
    Next i
    If seq.Count <> initial Then RemoveUnreturnedEffect seq, existing, frame, kind
    If seq.Count <> initial Then message = message & " Check the Animation Pane and use Undo."
    On Error GoTo 0
    Reject message
End Sub

Private Sub AnimateOne(ByVal s As Slide, ByVal frame As Shape, ByVal kind As MsoAnimEffect)
    Dim targets As New Collection
    targets.Add frame
    AnimateGroup s, targets, kind
End Sub

' Strings come from RibbonX to keep the manually importable VBA module ASCII.
' An English fallback also supports calling LGAnimationSample from a PPTM.
Private Function GalleryLabels(ByVal control As IRibbonControl) As Variant
    Dim labels As Variant
    If control Is Nothing Then
        labels = Split("Soft entrances|Reveal and breathe|Staggered entrance|Press Space for each effect|Press Space once for all three|Fade|Faded zoom|Ascend|Wipe|Expand|Breathe|Liquid glass|Jade|Amber|Unavailable", "|")
    Else
        labels = Split(control.Tag, "|")
    End If
    If UBound(labels) <> 14 Then Reject "Update the Liquid Glass Ribbon and add-in together."
    GalleryLabels = labels
End Function

Private Function SampleText(ByVal s As Slide, ByVal caption As String, ByVal x As Single, ByVal y As Single, _
                            ByVal w As Single, ByVal h As Single, ByVal pts As Single, ByVal ink As Long, Optional ByVal centered As Boolean = False) As Shape
    Dim item As Shape
    Set item = s.Shapes.AddTextbox(msoTextOrientationHorizontal, x, y, w, h)
    item.Fill.Visible = msoFalse
    item.Line.Visible = msoFalse
    With item.TextFrame
        .AutoSize = ppAutoSizeNone
        .WordWrap = msoFalse
        .VerticalAnchor = msoAnchorMiddle
        .MarginLeft = 0: .MarginRight = 0
        .MarginTop = 0: .MarginBottom = 0
        .TextRange.Text = caption
        .TextRange.Font.Name = "Segoe UI"
        .TextRange.Font.NameFarEast = "Microsoft YaHei"
        .TextRange.Font.Size = pts
        .TextRange.Font.Color.RGB = ink
        If pts >= 22 Then .TextRange.Font.Bold = msoTrue
        If centered Then .TextRange.ParagraphFormat.Alignment = ppAlignCenter
    End With
    Set SampleText = item
End Function

Private Sub GalleryBackdrop(ByVal s As Slide, ByVal pageNo As Long, ByVal labels As Variant)
    Dim item As Shape, i As Long, x As Single, y As Single, palette As Variant, hint As String
    s.FollowMasterBackground = msoFalse
    With s.Background.Fill
        .Visible = msoTrue
        .ForeColor.RGB = RGB(7, 16, 40)
        .BackColor.RGB = RGB(24, 46, 77)
        .TwoColorGradient msoGradientDiagonalUp, 1
    End With
    palette = Array(RGB(71, 145, 255), RGB(23, 221, 202), RGB(252, 155, 96))
    For i = 0 To 2
        x = 42 + i * 288
        y = IIf(i = 1, 155, 226)
        Set item = s.Shapes.AddShape(msoShapeOval, x, y, 180, 180)
        item.Line.Visible = msoFalse
        With item.Fill
            .ForeColor.RGB = palette(i)
            .BackColor.RGB = RGB(13, 32, 82)
            .TwoColorGradient msoGradientDiagonalDown, 1
        End With
        Set item = s.Shapes.AddShape(msoShapeOval, x + 92, y + 6, 174, 174)
        item.Fill.Visible = msoFalse
        item.Line.ForeColor.RGB = palette(i)
        item.Line.Weight = 1.5
        item.Line.Transparency = 0.26
    Next i
    Set item = SampleText(s, "LIULI     /     NATIVE MOTION", 60, 33, 600, 21, 12, RGB(152, 202, 255))
    Set item = SampleText(s, "0" & CStr(pageNo) & "     /     03", 820, 33, 125, 21, 12, RGB(152, 202, 255))
    Set item = SampleText(s, CStr(labels(pageNo - 1)), 58, 63, 840, 62, 36, RGB(240, 249, 255))
    Set item = s.Shapes.AddLine(60, 453, 900, 453)
    item.Line.ForeColor.RGB = RGB(83, 106, 144)
    item.Line.Weight = 0.7
    hint = CStr(labels(3))
    If pageNo = 3 Then hint = CStr(labels(4))
    Set item = SampleText(s, hint, 60, 468, 630, 32, 15, RGB(201, 223, 245))
    Set item = SampleText(s, "F5     /     SPACE", 777, 468, 165, 32, 12, RGB(152, 202, 255))
End Sub

Private Sub GalleryMotion(ByVal s As Slide, ByVal cards As Collection, ByVal kind As MsoAnimEffect, _
                          ByVal cascade As Boolean, ByVal description As String, ByVal unavailable As String, ByRef warnings As String)
    Dim item As Shape, reason As String, x As Single
    On Error GoTo Unsupported
    AnimateGroup s, cards, kind, cascade
    Exit Sub
Unsupported:
    reason = Err.Description
    On Error GoTo 0
    x = cards(1).Left
    Set item = SampleText(s, unavailable, x, 409, 264, 25, 13, RGB(255, 184, 144), True)
    warnings = warnings & vbCrLf & description & " - " & reason
End Sub

Private Sub BuildGallerySlide(ByVal doc As Presentation, ByVal pageNo As Long, ByVal labels As Variant, ByRef warnings As String)
    Dim s As Slide, item As Shape, card As Shape, cards As New Collection, one As Collection
    Dim presets As Variant, kinds As Variant, i As Long, pos As Long, caption As String, x As Single
    Set s = doc.Slides.Add(pageNo, ppLayoutBlank)
    GalleryBackdrop s, pageNo, labels
    presets = Array(DEFAULT_OPTICAL, "jade", "amber")
    kinds = Array(msoAnimEffectFade, msoAnimEffectFadedZoom, msoAnimEffectAscend, msoAnimEffectWipe, msoAnimEffectExpand, msoAnimEffectGrowShrink)
    For i = 0 To 2
        pos = (pageNo - 1) * 3 + i
        caption = CStr(labels(5 + pos))
        x = 60 + 288 * i
        Set item = SampleText(s, caption, x, 202, 264, 162, 26, RGB(251, 253, 255), True)
        Set card = RenderOne(s, item, CStr(presets(i)), "static", "radius=0.18;readable=2;profile=0.65")
        cards.Add card
    Next i
    If pageNo = 3 Then
        GalleryMotion s, cards, msoAnimEffectAscend, True, CStr(labels(2)), CStr(labels(14)), warnings
    Else
        For i = 1 To 3
            pos = (pageNo - 1) * 3 + i - 1
            Set one = New Collection
            one.Add cards(i)
            GalleryMotion s, one, CLng(kinds(pos)), False, CStr(labels(5 + pos)), CStr(labels(14)), warnings
        Next i
    End If
End Sub

Public Sub LGAnimationGallery(control As IRibbonControl)
    Dim doc As Presentation, labels As Variant, i As Long, warnings As String, reason As String
    On Error GoTo Failed
    labels = GalleryLabels(control)
    Set doc = Presentations.Add(msoTrue)
    doc.PageSetup.SlideWidth = 960
    doc.PageSetup.SlideHeight = 540
    For i = 1 To 3
        BuildGallerySlide doc, i, labels, warnings
    Next i
    doc.Windows(1).View.GotoSlide 1
    If warnings <> "" Then MsgBox "These samples could not be added:" & warnings, vbExclamation, "Liquid Glass"
    Exit Sub
Failed:
    reason = Err.Description
    On Error Resume Next
    If Not doc Is Nothing Then
        doc.Saved = msoTrue
        doc.Close
    End If
    MsgBox reason, vbExclamation, "Liquid Glass"
End Sub

Public Sub LGAnimationSample()
    Dim control As IRibbonControl
    LGAnimationGallery control
End Sub

' Explicit Windows host smoke test. Runs only on a new, temporary presentation.
' To run from the VBA immediate window: Application.Run "LiquidGlass.ppam!LGGroupSmoke"
Public Sub LGGroupSmoke()
    On Error GoTo Failed
    Dim report As String
    report = LGGroupProbe()
    MsgBox report, vbInformation, "Liquid Glass"
    Exit Sub
Failed:
    MsgBox Err.Description, vbCritical, "Liquid Glass"
End Sub

' Run in LGGroupProbe's disposable deck only. Exercise rotation without
' rebuilding a group, sync across slides, and derive a real dual-card GIF.
Private Sub ProbeLinkedPair(ByVal doc As Presentation, ByVal s As Slide, ByVal frame As Shape, ByVal second As Shape, ByRef phase As String)
    Dim sample As Slide, derived As Slide, lowCard As Shape, highCard As Shape, shapeA As Shape, shapeB As Shape
    Dim checked As Shape, source As Shape, plate As Shape, pair As Shape, bg As Shape, fg As Shape
    Dim targets As New Collection, linkedID As String, prior As Long, count As Long, approved As Collection
    phase = "rotate in place"
    prior = frame.Id
    frame.Rotation = 18
    Set checked = RenderOne(s, frame, "jade", "static", "light=45;readable=1")
    If checked.Id <> prior Or Abs(Clockwise(checked) - 18) > 0.01 Then Reject "Rotation changed on refresh."
    frame.Rotation = 0
    phase = "link two styles"
    Set checked = RenderOne(s, second, "crystal", "static", "readable=2")
    targets.Add frame
    targets.Add second
    SetStyleLinks s, targets, True
    InspectPair frame, source, plate
    linkedID = StyleID(source)
    If Len(linkedID) <> 32 Then Reject "Missing style ID."
    InspectPair second, source, plate
    If StyleID(source) <> linkedID Then Reject "The two components have different style IDs."
    If LCase$(source.Tags.Item(PRESETKEY)) <> "crystal" Then Reject "Link changed appearance."
    phase = "copy linked style to another page"
    Set sample = doc.Slides.Add(2, ppLayoutBlank)
    Set bg = sample.Shapes.AddShape(msoShapeRectangle, 20, 20, 350, 130)
    bg.Fill.ForeColor.RGB = RGB(16, 100, 182)
    Set shapeA = sample.Shapes.AddTextbox(msoTextOrientationHorizontal, 40, 60, 138, 55)
    shapeA.TextFrame.AutoSize = ppAutoSizeNone
    shapeA.TextFrame.TextRange.Text = "First"
    Set shapeB = sample.Shapes.AddTextbox(msoTextOrientationHorizontal, 202, 60, 138, 55)
    shapeB.TextFrame.AutoSize = ppAutoSizeNone
    shapeB.TextFrame.TextRange.Text = "Last"
    Set fg = sample.Shapes.AddShape(msoShapeOval, 300, 70, 15, 15)
    Set lowCard = RenderOne(sample, shapeA, "amber", "static", "preset", False, linkedID)
    Set highCard = RenderOne(sample, shapeB, "diamond", "static")
    phase = "sync while keeping local backing"
    count = SyncLinked(s, frame)
    If count <> 3 Then Reject "Wrong number of linked members."
    InspectPair second, source, plate
    If LCase$(source.Tags.Item(PRESETKEY)) <> "jade" Or InStr(1, source.Tags.Item(MATOPT), "readable=2", vbTextCompare) = 0 Then Reject "Local backing changed."
    InspectPair lowCard, source, plate
    If LCase$(source.Tags.Item(PRESETKEY)) <> "jade" Or LCase$(source.Tags.Item(MATOPT)) <> "light=45" Then Reject "Cross-slide sync failed."
    InspectPair highCard, source, plate
    If LCase$(source.Tags.Item(PRESETKEY)) <> "diamond" Or StyleID(source) <> "" Then Reject "Unlinked style changed."
    SetStyleLinks s, targets, False
    InspectPair second, source, plate
    If StyleID(source) <> "" Then Reject "Unlink failed."
    phase = "derive paired text boxes on a new slide"
    Set derived = CreatePairPage(sample, lowCard, highCard)
    If sample.Shapes.Count <> 4 Or derived.Shapes.Count <> 3 Or derived.SlideIndex <> 3 Then Reject "Pair structure changed."
    If derived.Shapes(1).Name <> bg.Name Or derived.Shapes(3).Name <> fg.Name Then Reject "Pair changed unrelated layers."
    InspectPair lowCard, source, plate
    If StyleID(source) <> linkedID Or source.TextFrame.TextRange.Text <> "First" Then Reject "Pair edited the source."
    InspectPair highCard, source, plate
    Set pair = derived.Shapes(2)
    Set approved = PageTargets(derived)
    If approved.Count <> 0 Or pair.GroupItems.Count <> 3 Then Reject "Pair mistaken for a refreshable component."
    If Detached(pair.GroupItems(2)) Or StyleID(pair.GroupItems(2)) <> "" Then Reject "Pair retained tags."
    If pair.GroupItems(2).TextFrame.TextRange.Text <> "First" Or pair.GroupItems(3).TextFrame.TextRange.Text <> "Last" Then Reject "Pair text changed."
    phase = "animate a finished pair"
    AnimateOne derived, pair, msoAnimEffectAscend
    If derived.TimeLine.MainSequence(1).Shape.Id <> pair.Id Then Reject "Pair animation moved off the group."
    derived.Delete
    sample.Delete
End Sub

' Keep the first native fade in place during all additional checks.
Private Sub ProbeNative(ByVal s As Slide, ByVal frame As Shape, ByVal second As Shape, ByVal bg As Shape, ByRef phase As String)
    Dim kind As Variant, seq As Sequence, cards As New Collection, invalid As New Collection, blocked As Boolean
    Set seq = s.TimeLine.MainSequence
    For Each kind In Array(msoAnimEffectFadedZoom, msoAnimEffectGrowShrink, msoAnimEffectAscend, msoAnimEffectWipe, msoAnimEffectExpand)
        phase = "native effect " & CStr(kind)
        AnimateOne s, second, CLng(kind)
        If seq.Count <> 2 Or seq(2).Shape.Id <> second.Id Or seq(2).EffectType <> CLng(kind) Then Reject "Animation target changed."
        seq(2).Delete
    Next kind
    phase = "reject a mixed selection before animation"
    invalid.Add frame
    invalid.Add bg
    On Error Resume Next
    Err.Clear
    AnimateGroup s, invalid, msoAnimEffectAscend, True
    blocked = Err.Number <> 0
    On Error GoTo 0
    If Not blocked Or seq.Count <> 1 Then Reject "Unexpected partial animation."
    phase = "stagger by visual position"
    cards.Add second
    cards.Add frame
    AnimateGroup s, cards, msoAnimEffectAscend, True
    If seq.Count <> 3 Or seq(2).Shape.Id <> frame.Id Or seq(3).Shape.Id <> second.Id Then Reject "Stagger order changed."
    If seq(2).Timing.TriggerType <> msoAnimTriggerOnPageClick Or seq(3).Timing.TriggerType <> msoAnimTriggerWithPrevious Then Reject "Extra click in stagger."
    If Abs(seq(3).Timing.TriggerDelayTime - 0.12) > 0.005 Then Reject "Missing stagger delay."
    If seq(1).Shape.Id <> frame.Id Or seq(1).EffectType <> msoAnimEffectFade Then Reject "Original animation changed."
    seq(3).Delete
    seq(2).Delete
End Sub

Public Function LGGroupProbe() As String
    Dim doc As Presentation, s As Slide, bg As Shape, sh As Shape, plate As Shape, other As Shape
    Dim frame As Shape, second As Shape, result As Shape, restored As Shape, clone As Shape, members As ShapeRange
    Dim fs As Object, temp As String, path As String, uid As String, initialId As Long, plateId As Long
    Dim phase As String, failure As String, blocked As Boolean, madeTemp As Boolean
    On Error GoTo Failed
    phase = "create temporary document"
    Set fs = CreateObject("Scripting.FileSystemObject")
    temp = fs.BuildPath(fs.GetSpecialFolder(2).Path, fs.GetTempName)
    fs.CreateFolder temp
    madeTemp = True
    path = fs.BuildPath(temp, "component-smoke.pptx")
    Set doc = Presentations.Add(msoTrue)
    Set s = doc.Slides.Add(1, ppLayoutBlank)
    Set bg = s.Shapes.AddShape(msoShapeRectangle, 20, 20, 350, 130)
    bg.Fill.ForeColor.RGB = RGB(16, 100, 182)
    Set sh = s.Shapes.AddShape(msoShapeRoundedRectangle, 40, 45, 140, 62)
    sh.Fill.Visible = msoTrue
    sh.Line.Visible = msoTrue
    sh.TextFrame.TextRange.Text = "Editable"
    sh.TextFrame.TextRange.Font.Color.RGB = RGB(30, 30, 30)
    Set other = s.Shapes.AddShape(msoShapeOval, 145, 53, 108, 84)
    other.TextFrame.TextRange.Text = "Second"
    other.Fill.Visible = msoFalse
    other.Line.Visible = msoTrue
    phase = "two independent native groups"
    Set frame = RenderOne(s, sh, "jade", "static", "light=45;localbevel=0.2")
    Set second = RenderOne(s, other, "crystal", "static")
    If s.Shapes.Count <> 3 Or TopIndex(s, frame) <> 2 Or TopIndex(s, second) <> 3 Then Reject "Wrong group stacking."
    InspectPair frame, sh, plate
    uid = frame.Tags.Item(INSTANCEKEY)
    If uid = second.Tags.Item(INSTANCEKEY) Then Reject "IDs collided."
    If SelectedFrame(plate).Id <> frame.Id Or SelectedFrame(sh).Id <> frame.Id Then Reject "Member selection failed."
    If BackingMode(sh) <> "1" Then Reject "Dark text detection failed."
    ProbeLinkedPair doc, s, frame, second, phase
    phase = "duplicate and remove copy"
    Set members = frame.Duplicate
    Set clone = members(1)
    clone.Left = 270
    Set clone = RenderOne(s, clone, "", "")
    If clone.Tags.Item(INSTANCEKEY) = uid Or frame.Tags.Item(INSTANCEKEY) <> uid Then Reject "Copy isolation failed."
    Set restored = RemoveComponent(s, clone)
    If Detached(restored) Or restored.Fill.Visible <> msoTrue Or restored.Line.Visible <> msoTrue Then Reject "Copy restoration failed."
    restored.Delete
    phase = "native group animation and in-place re-render"
    frame.Left = 44
    frame.Width = 153
    InspectPair frame, sh, plate
    sh.TextFrame.TextRange.Text = "Edited"
    initialId = frame.Id
    plateId = plate.Id
    AnimateOne s, frame, msoAnimEffectFade
    Set result = RenderOne(s, frame, "amber", "static", "readable=1;profile=0.2")
    phase = "switch to liquid glass and refresh in place"
    Set result = RenderOne(s, result, DEFAULT_OPTICAL, "static")
    Set result = RenderOne(s, result, "", "")
    InspectPair result, sh, plate
    If result.Id <> initialId Or plate.Id <> plateId Or result.Tags.Item(INSTANCEKEY) <> uid Then Reject "Static component was replaced."
    If s.TimeLine.MainSequence.Count <> 1 Then Reject "Expected one group animation."
    If s.TimeLine.MainSequence(1).Shape.Id <> initialId Then Reject "Animation moved off the group."
    ProbeNative s, frame, second, bg, phase
    phase = "protect animation"
    On Error Resume Next
    Err.Clear
    Set restored = RemoveComponent(s, result)
    blocked = Err.Number <> 0
    On Error GoTo Failed
    If Not blocked Then Reject "Removed an animated group."
    phase = "embed GIF and restore source"
    Set second = RenderOne(s, second, "", "fusion")
    InspectPair second, sh, plate
    If plate.Type <> msoPicture Then Reject "Fusion must embed a picture."
    phase = "native entrance on a GIF group"
    AnimateOne s, second, msoAnimEffectFade
    If s.TimeLine.MainSequence(2).Shape.Id <> second.Id Then Reject "GIF entrance moved off the group."
    s.TimeLine.MainSequence(2).Delete
    Set restored = RemoveComponent(s, second)
    If Detached(restored) Or restored.Fill.Visible <> msoFalse Or restored.Line.Visible <> msoTrue Then Reject "Original formatting did not return."
    If restored.TextFrame.TextRange.Text <> "Second" Then Reject "Source text changed."
    If doc.Slides.Count <> 1 Or s.Shapes.Count <> 3 Or TopIndex(s, bg) <> 1 Then Reject "Extra shapes or slides."
    phase = "save, close and reopen ordinary PPTX"
    doc.SaveAs path, ppSaveAsOpenXMLPresentation
    doc.Close
    Set doc = Nothing
    Set doc = Presentations.Open(path, msoTrue, msoFalse, msoTrue)
    Set s = doc.Slides(1)
    Set frame = s.Shapes(2)
    Resolve s, frame, sh, plate
    If frame.Tags.Item(INSTANCEKEY) <> uid Or sh.TextFrame.TextRange.Text <> "Edited" Then Reject "Component did not persist."
    If LCase$(sh.Tags.Item(PRESETKEY)) <> DEFAULT_OPTICAL Then Reject "Liquid material did not persist."
    If plate.Fill.Type <> msoFillPicture Or s.TimeLine.MainSequence(1).Shape.Id <> frame.Id Then Reject "Picture or animation did not persist."
    phase = "manual ungroup protection"
    Set members = frame.Ungroup
    On Error Resume Next
    Err.Clear
    Resolve s, members(1), sh, plate
    blocked = Err.Number <> 0
    On Error GoTo Failed
    If Not blocked Or s.Shapes.Count <> 4 Then Reject "Detached layer accepted."
    LGGroupProbe = "PASS: groups, rotation, style sync, paired cards, copy, formatting, seven native presets, liquid glass, static refresh, GIF, PPTX reopen, detached-layer protection."
CleanUp:
    On Error Resume Next
    If Not doc Is Nothing Then
        doc.Saved = msoTrue
        doc.Close
    End If
    If madeTemp Then
        If fs.FolderExists(temp) Then fs.DeleteFolder temp, True
    End If
    On Error GoTo 0
    If failure <> "" Then Reject failure
    Exit Function
Failed:
    failure = "FAIL at " & phase & ": " & Err.Description
    Resume CleanUp
End Function
