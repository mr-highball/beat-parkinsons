program archivepairs;
{$mode objfpc}{$H+}
uses Classes, SysUtils, StrUtils, Process;

type
  TIntList = array of Integer;
  TStringArray = array of String;
  TNode = record
    Next: array[0..36] of Integer;
    Fail: Integer;
    Found: TIntList;
  end;
  TClaim = record
    Id, Food, Symptom: String;
    FoodTerm, SymptomTerm, Total, SourceTexts, Culture, Conversations: Integer;
    FirstSource, FirstCulture: String;
  end;

var
  Nodes: array of TNode;
  Claims: array of TClaim;
  FoodNames, SymptomNames: TStringList;
  TermsFound: array of Boolean;
  Code: array[0..255] of Byte;
  Git: TProcess;
  Repo, Revision, Review, Packet, Scratch, Tree, Inventory: String;
  DocumentFile, HitsFile, ErrorsFile, Output: TextFile;
  DocBuf, HitBuf: array[0..32767] of Char;
  FileCount, Eligible, SkippedKind, BinaryCount: Integer;
  TotalBytes: Int64;

function GitOutput(const Args: array of String): String;
var ProcessArgs: TStringArray; I: Integer;
begin
  SetLength(ProcessArgs,Length(Args)+2);
  ProcessArgs[0]:='-C'; ProcessArgs[1]:=Repo;
  for I:=0 to High(Args) do ProcessArgs[I+2]:=Args[I];
  if not RunCommand('git',ProcessArgs,Result,[poNoConsole]) then
    raise Exception.Create('Git read failed: '+Args[0]);
end;

procedure OpenOutput(var F: TextFile; const Name: String);
begin
  AssignFile(F,Name); Rewrite(F); SetTextLineEnding(F,#10);
end;

function Norm(const S: String): String;
var I: Integer; N: Byte; Space: Boolean;
begin
  Result:=' '; Space:=True;
  for I:=1 to Length(S) do begin
    N:=Code[Ord(S[I])];
    if N=0 then begin
      if not Space then Result:=Result+' ';
      Space:=True
    end else begin
      if N<=10 then Result:=Result+Chr(Ord('0')+N-1)
      else Result:=Result+Chr(Ord('a')+N-11);
      Space:=False
    end
  end;
  if not Space then Result:=Result+' ';
end;

procedure AddPattern(const Term: String; TermId: Integer);
var Word: String; At,I,J,N: Integer;
begin
  Word:=Norm(Term);
  if Length(Word)<3 then Exit;
  At:=0;
  for I:=1 to Length(Word) do begin
    N:=Code[Ord(Word[I])];
    if Nodes[At].Next[N]=0 then begin
      J:=Length(Nodes); SetLength(Nodes,J+1); Nodes[At].Next[N]:=J
    end;
    At:=Nodes[At].Next[N]
  end;
  for J in Nodes[At].Found do if J=TermId then Exit;
  N:=Length(Nodes[At].Found); SetLength(Nodes[At].Found,N+1);
  Nodes[At].Found[N]:=TermId;
end;

procedure AddVocabulary(Lines, Names: TStringList; TermOffset: Integer);
var I,Id: Integer; Fields,Terms: TStringArray; Term: String;
begin
  for I:=1 to Lines.Count-1 do begin
    if Lines[I]='' then Continue;
    Fields:=Lines[I].Split(#9);
    if Length(Fields)<>2 then raise Exception.Create('Unexpected vocabulary row');
    Id:=Names.Add(Fields[0])+TermOffset; AddPattern(Fields[0],Id);
    Terms:=Fields[1].Split('|');
    for Term in Terms do AddPattern(Term,Id)
  end;
end;

procedure CompileMatcher;
var Queue: TIntList; Head,Tail,At,Child,N,F,J,L: Integer;
begin
  SetLength(Queue,Length(Nodes)); Head:=0; Tail:=0;
  for N:=0 to 36 do if Nodes[0].Next[N]<>0 then begin
    Queue[Tail]:=Nodes[0].Next[N]; Inc(Tail)
  end;
  while Head<Tail do begin
    At:=Queue[Head]; Inc(Head);
    for N:=0 to 36 do begin
      F:=Nodes[Nodes[At].Fail].Next[N]; Child:=Nodes[At].Next[N];
      if Child=0 then Nodes[At].Next[N]:=F else begin
        Nodes[Child].Fail:=F;
        for J in Nodes[F].Found do begin
          L:=Length(Nodes[Child].Found); SetLength(Nodes[Child].Found,L+1);
          Nodes[Child].Found[L]:=J
        end;
        Queue[Tail]:=Child; Inc(Tail)
      end
    end
  end
end;

procedure Prepare;
var Lines: TStringList; I,N: Integer; F: TStringArray;
begin
  for I:=0 to 9 do Code[Ord('0')+I]:=I+1;
  for I:=0 to 25 do begin Code[Ord('A')+I]:=I+11; Code[Ord('a')+I]:=I+11 end;
  SetLength(Nodes,1);
  Lines:=TStringList.Create;
  try
    Lines.LoadFromFile(Packet+'exposure-terms.tsv'); AddVocabulary(Lines,FoodNames,0);
    Lines.Text:=GitOutput(['show',Revision+':experiments/1000_see_what_sticks_food_round_2/symptoms.tsv']);
    AddVocabulary(Lines,SymptomNames,FoodNames.Count);
    SetLength(TermsFound,FoodNames.Count+SymptomNames.Count);
    CompileMatcher;
    Lines.LoadFromFile(Packet+'oracle-baseline.tsv');
    SetLength(Claims,Lines.Count-1);
    for I:=1 to Lines.Count-1 do begin
      F:=Lines[I].Split(#9); N:=I-1; Claims[N].Id:=F[0]; Claims[N].Food:=F[1]; Claims[N].Symptom:=F[3];
      Claims[N].FoodTerm:=FoodNames.IndexOf(F[1]); Claims[N].SymptomTerm:=SymptomNames.IndexOf(F[3]);
      if (Claims[N].FoodTerm<0) or (Claims[N].SymptomTerm<0) then raise Exception.Create('Target missing from vocabulary: '+F[0]);
      Inc(Claims[N].SymptomTerm,FoodNames.Count);
    end;
  finally Lines.Free end;
end;

procedure PushSymbol(var State: Integer; N: Byte); inline;
var Id: Integer;
begin
  State:=Nodes[State].Next[N];
  for Id in Nodes[State].Found do TermsFound[Id]:=True;
end;

procedure Scan(const Oid,Path: String);
var Header,SizeText,Kind: String; Buf: array[0..65535] of Byte;
  Size,Remaining: Int64; ReadCount,Wanted,I,State,Matching: Integer;
  B,N: Byte; LastWasSpace,HasNul: Boolean;
begin
  Header:='';
  repeat
    Git.Output.ReadBuffer(B,1);
    if B<>10 then Header:=Header+Chr(B);
    if Length(Header)>100 then raise Exception.Create('Invalid Git object header');
  until B=10;
  if not StartsStr(Oid+' blob ',Header) then raise Exception.Create('Git object unavailable: '+Path);
  SizeText:=Copy(Header,Length(Oid)+7,MaxInt); Size:=StrToInt64(SizeText); Remaining:=Size;
  FillChar(TermsFound[0],Length(TermsFound)*SizeOf(Boolean),0);
  State:=0; LastWasSpace:=True; HasNul:=False; PushSymbol(State,0);
  while Remaining>0 do begin
    if Remaining>SizeOf(Buf) then Wanted:=SizeOf(Buf) else Wanted:=Remaining;
    ReadCount:=Git.Output.Read(Buf,Wanted);
    if ReadCount<=0 then raise Exception.Create('Incomplete source: '+Path);
    for I:=0 to ReadCount-1 do begin
      B:=Buf[I]; if B=0 then HasNul:=True;
      N:=Code[B];
      if (N<>0) or not LastWasSpace then PushSymbol(State,N);
      LastWasSpace:=N=0
    end;
    Dec(Remaining,ReadCount)
  end;
  PushSymbol(State,0);
  Git.Output.ReadBuffer(B,1); if B<>10 then raise Exception.Create('Invalid Git object framing');
  Inc(TotalBytes,Size);
  if HasNul then begin Inc(BinaryCount); WriteLn(ErrorsFile,Path,#9,'NUL in text extension'); Exit end;
  Inc(Eligible); Matching:=0;
  if Pos('/Cultural-and-Experiential/Conversations/',Path)>0 then Kind:='conversation'
  else if Pos('/Cultural-and-Experiential/',Path)>0 then Kind:='cultural'
  else if Pos('/Source-Text/',Path)>0 then Kind:='source_text'
  else Kind:='other';
  for I:=0 to High(Claims) do if TermsFound[Claims[I].FoodTerm] and TermsFound[Claims[I].SymptomTerm] then begin
    Inc(Matching); Inc(Claims[I].Total);
    if Kind='source_text' then begin
      Inc(Claims[I].SourceTexts); if Claims[I].FirstSource='' then Claims[I].FirstSource:=Path
    end;
    if (Kind='cultural') or (Kind='conversation') then begin
      Inc(Claims[I].Culture); if Claims[I].FirstCulture='' then Claims[I].FirstCulture:=Path
    end;
    if Kind='conversation' then Inc(Claims[I].Conversations);
    WriteLn(HitsFile,Claims[I].Id,#9,Oid,#9,Kind,#9,Path)
  end;
  WriteLn(DocumentFile,Oid,#9,Size,#9,Matching,#9,Path)
end;

procedure Run;
var P,E,T,I: Integer; RecordText,Oid,Path,Ext,Mode: String;
  Oids,Paths: TStringList; RequestFile: TextFile;
begin
  Repo:=ExpandFileName(ParamStr(1)); Revision:=ParamStr(2); Review:=IncludeTrailingPathDelimiter(ExpandFileName(ParamStr(3)));
  Packet:=Review+'experiments/1000_see_what_sticks_food_round_2/followup/open-review-dec03/';
  Scratch:=Review+'build/round2-open-review/'; ForceDirectories(Scratch);
  Tree:=Trim(GitOutput(['rev-parse',Revision+':research']));
  Inventory:=GitOutput(['ls-tree','-rz','--format=%(objectmode)%x09%(objectname)%x09%(path)',Revision,'--','research']);
  Prepare;
  OpenOutput(DocumentFile,Scratch+'git-archive-documents.tsv'); SetTextBuf(DocumentFile,DocBuf); WriteLn(DocumentFile,'blob',#9,'bytes',#9,'matched_targets',#9,'path');
  OpenOutput(HitsFile,Scratch+'git-archive-candidate-paths.tsv'); SetTextBuf(HitsFile,HitBuf); WriteLn(HitsFile,'id',#9,'blob',#9,'kind',#9,'path');
  OpenOutput(ErrorsFile,Packet+'git-archive-errors.tsv'); WriteLn(ErrorsFile,'path',#9,'error');
  Oids:=TStringList.Create;
  Paths:=TStringList.Create;
  try
    OpenOutput(RequestFile,Scratch+'git-archive-object-list.txt');
    try
      P:=1;
      while P<=Length(Inventory) do begin
        E:=PosEx(#0,Inventory,P); if E=0 then raise Exception.Create('Truncated tree inventory');
        RecordText:=Copy(Inventory,P,E-P); T:=Pos(#9,RecordText); Mode:=Copy(RecordText,1,T-1); Delete(RecordText,1,T);
        T:=Pos(#9,RecordText); Oid:=Copy(RecordText,1,T-1); Path:=Copy(RecordText,T+1,MaxInt); Ext:=LowerCase(ExtractFileExt(Path));
        Inc(FileCount);
        if ((Mode='100644') or (Mode='100755')) and ((Ext='.txt') or (Ext='.md') or (Ext='.tsv')) then begin
          Oids.Add(Oid); Paths.Add(Path); WriteLn(RequestFile,Oid)
        end else Inc(SkippedKind);
        P:=E+1
      end
    finally CloseFile(RequestFile) end;
    Git.Executable:='git'; Git.Parameters.Add('-C'); Git.Parameters.Add(Repo);
    Git.Parameters.Add('cat-file'); Git.Parameters.Add('--batch'); Git.Options:=[poNoConsole];
    Git.InputDescriptor.FileName:=Scratch+'git-archive-object-list.txt';
    Git.OutputDescriptor.IOType:=iotPipe;
    Git.Execute;
    for I:=0 to Oids.Count-1 do begin
      Scan(Oids[I],Paths[I]);
      if ((I+1) mod 2500)=0 then begin WriteLn('Read ',I+1,' Git texts, ',TotalBytes,' bytes'); Flush(System.Output) end
    end;
    Git.WaitOnExit;
    if Git.ExitStatus<>0 then raise Exception.Create('Git blob reader failed')
  finally Paths.Free; Oids.Free end;
  CloseFile(DocumentFile); CloseFile(HitsFile); CloseFile(ErrorsFile);
  OpenOutput(Output,Packet+'git-archive-cooccurrence.tsv');
  WriteLn(Output,'id',#9,'ingredient',#9,'symptom',#9,'matched_files',#9,'source_text_files',#9,'cultural_files',#9,'conversation_files',#9,'first_source_text',#9,'first_cultural_source');
  for I:=0 to High(Claims) do with Claims[I] do
    WriteLn(Output,Id,#9,Food,#9,Symptom,#9,Total,#9,SourceTexts,#9,Culture,#9,Conversations,#9,FirstSource,#9,FirstCulture);
  CloseFile(Output);
  OpenOutput(Output,Packet+'git-archive-inventory.tsv');
  WriteLn(Output,'git_revision',#9,'research_tree',#9,'tracked_entries',#9,'text_files_read',#9,'bytes_in_text_extensions',#9,'nontext_extensions_or_modes',#9,'skipped_nul',#9,'claims',#9,'ingredients',#9,'symptoms');
  WriteLn(Output,Revision,#9,Tree,#9,FileCount,#9,Eligible,#9,TotalBytes,#9,SkippedKind,#9,BinaryCount,#9,Length(Claims),#9,FoodNames.Count,#9,SymptomNames.Count);
  CloseFile(Output);
  WriteLn('Scanned ',Eligible,' committed archive texts for ',Length(Claims),' pairs; NUL-skipped files: ',BinaryCount);
end;

begin
  if ParamCount<>3 then begin WriteLn('Usage: archivepairs REPO GIT_REVISION REVIEW_ROOT'); Halt(2) end;
  FoodNames:=TStringList.Create; SymptomNames:=TStringList.Create; Git:=TProcess.Create(nil);
  try Run finally Git.Free; FoodNames.Free; SymptomNames.Free end
end.
