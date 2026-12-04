{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
program MaintainerCatalogFixture;
{$mode delphi}{$H+}{$codepage utf8}
uses
  {$IFDEF UNIX}cwstring,{$ENDIF}
  {$IFDEF WINDOWS}Windows,{$ENDIF}
  Classes, SysUtils, fpjson, parkinsonsoracle.catalog;

const
  SourcePath: UTF8String = 'research/2020-2024/Source-Text/2020-PMID85000001-Native-α.txt';
  EditPath = 'research/2020-2024/Source-Text/nested/ordinary.md';
  DeletePath = 'research/2015-2019/Cultural-and-Experiential/Conversations/small.tsv';
  PagePath = 'research/2020-2024/Source-Text/page.txt';
  TermsPath = 'research/2020-2024/Source-Text/terms.txt';
  OriginalEdit: UTF8String = 'nativefixturematch betatwo';
var
  GRoot: String;
  GChecks: TJSONArray;

procedure Require(ACondition: Boolean; const AName: String);
begin
  if not ACondition then
    raise Exception.Create('Catalog fixture failed: ' + AName);
  GChecks.Add(AName);
end;

function PhysicalPath(const ARelative: String): String;
begin
  Result := GRoot + StringReplace(ARelative, '/', DirectorySeparator, [rfReplaceAll]);
end;

procedure Put(const ARelative: String; const AText: UTF8String);
var
  LStream: TStream;
  LPath: String;
  {$IFDEF WINDOWS}
  LHandle: THandle;
  LWidePath: UnicodeString;
  {$ENDIF}
begin
  LPath := PhysicalPath(ARelative);
  if not ForceDirectories(ExtractFileDir(LPath)) then
    raise EInOutError.Create('Cannot create owned fixture directory');
  {$IFDEF WINDOWS}
  LWidePath := UTF8Decode(UTF8String(LPath));
  LHandle := CreateFileW(PWideChar(LWidePath), GENERIC_WRITE, 0, nil, CREATE_ALWAYS,
    FILE_ATTRIBUTE_NORMAL, 0);
  if LHandle = INVALID_HANDLE_VALUE then
    RaiseLastOSError;
  LStream := nil;
  try
    LStream := THandleStream.Create(LHandle);
  except
    CloseHandle(LHandle);
    raise;
  end;
  {$ELSE}
  LStream := TFileStream.Create(LPath, fmCreate);
  {$ENDIF}
  try
    if Length(AText) > 0 then
      LStream.WriteBuffer(AText[1], Length(AText));
  finally
    LStream.Free;
    {$IFDEF WINDOWS}
    CloseHandle(LHandle);
    {$ENDIF}
  end;
end;

function Snapshot(ACatalog: TResearchCatalog; out ARevision: Int64): Integer;
var
  LStatus: TJSONObject;
begin
  LStatus := ACatalog.Status;
  try
    Require(LStatus.Integers['read_errors'] = 0, 'no read errors');
    ARevision := LStatus.Int64s['revision'];
    Result := LStatus.Integers['indexed'];
  finally
    LStatus.Free;
  end;
end;

function Count(ACatalog: TResearchCatalog; const ATerm: String): Integer;
var
  LResult: TJSONObject;
begin
  LResult := ACatalog.Search(ATerm, '', 0, 10, 'all');
  try
    Result := LResult.Integers['total'];
  finally
    LResult.Free;
  end;
end;

procedure CheckIdentifiers(ACatalog: TResearchCatalog);
var
  LIdentifiers: TJSONArray;
  LResult: TJSONObject;
  LRows, LMatches: TJSONArray;
  LIndex: Integer;
begin
  LIdentifiers := TJSONArray.Create(['PMID:85000001', 'PMC85000001',
    'https://doi.org/10.9999/maintainer.fixture']);
  try
    LResult := ACatalog.FindSources(LIdentifiers);
    try
      LRows := LResult.Arrays['results'];
      Require(LRows.Count = 3, 'exact identifier result count');
      for LIndex := 0 to LRows.Count - 1 do
      begin
        LMatches := LRows.Objects[LIndex].Arrays['matches'];
        Require((LMatches.Count = 1) and
          (LMatches.Objects[0].Strings['path'] = SourcePath),
          'exact identifier maps only to owned source ' + IntToStr(LIndex));
      end;
    finally
      LResult.Free;
    end;
  finally
    LIdentifiers.Free;
  end;
end;

procedure CheckSearchPages(ACatalog: TResearchCatalog);
var
  LFirst, LSecond: TJSONObject;
  LPaths: TStringList;
  LRow: TJSONData;
  LOffset: Integer;
begin
  LPaths := TStringList.Create;
  try
    LPaths.CaseSensitive := True;
    LPaths.Sorted := True;
    LPaths.Duplicates := dupError;
    LFirst := ACatalog.Search('nativefixturematch', '', 0, 2, 'all');
    try
      Require((LFirst.Integers['total'] = 3) and
        (LFirst.Arrays['matches'].Count = 2), 'first search page');
      LOffset := LFirst.Integers['next_offset'];
      Require(LOffset = 2, 'first search cursor');
      for LRow in LFirst.Arrays['matches'] do
        LPaths.Add(TJSONObject(LRow).Strings['path']);
    finally
      LFirst.Free;
    end;
    LSecond := ACatalog.Search('nativefixturematch', '', LOffset, 2, 'all');
    try
      Require((LSecond.Integers['total'] = 3) and
        (LSecond.Arrays['matches'].Count = 1), 'second search page');
      Require(LSecond.Find('next_offset').IsNull, 'terminal search cursor');
      for LRow in LSecond.Arrays['matches'] do
        LPaths.Add(TJSONObject(LRow).Strings['path']);
    finally
      LSecond.Free;
    end;
    Require((LPaths.Count = 3) and (LPaths.IndexOf(SourcePath) >= 0) and
      (LPaths.IndexOf(EditPath) >= 0) and (LPaths.IndexOf(DeletePath) >= 0),
      'complete disjoint search pages');
  finally
    LPaths.Free;
  end;
end;

procedure CheckSourcePages(ACatalog: TResearchCatalog; const AExpected: UTF8String);
var
  LPage: TJSONObject;
  LAll: UTF8String;
  LOffset, LNext: Int64;
  LParts: Integer;
  LRejected: Boolean;
begin
  LAll := '';
  LOffset := 0;
  LParts := 0;
  repeat
    LPage := ACatalog.ReadSource(PagePath, LOffset);
    try
      Inc(LParts);
      Require(LParts <= 4, 'bounded source pagination');
      LAll := LAll + UTF8String(LPage.Strings['text']);
      if LPage.Find('next_offset') = nil then
        Break;
      LNext := LPage.Int64s['next_offset'];
      Require(LNext > LOffset, 'source cursor advances');
      if LOffset = 0 then
        Require(LNext = 16383, 'page ends before split four-byte UTF-8 character');
      LOffset := LNext;
    finally
      LPage.Free;
    end;
  until False;
  Require((LParts = 2) and (LAll = AExpected), 'exact source byte reconstruction');
  LPage := ACatalog.ReadSource(PagePath, Length(AExpected));
  try
    Require((LPage.Strings['text'] = '') and
      (LPage.Find('next_offset') = nil), 'exact EOF source page');
  finally
    LPage.Free;
  end;
  LRejected := False;
  try
    LPage := ACatalog.ReadSource(PagePath, 16384);
    LPage.Free;
  except
    on ESourceReadError do
      LRejected := True;
  end;
  Require(LRejected, 'source offset requires UTF-8 boundary');
end;

procedure Run;
var
  LDatabase, LReceipt: String;
  LCatalog: TResearchCatalog;
  LPageText, LTerms: UTF8String;
  LInitial, LCurrent: Int64;
  LIndex, LCount: Integer;
  LRejected: Boolean;
  LPage, LResult: TJSONObject;
  LOutput: TFileStream;
  LBytes: UTF8String;
begin
  if ParamCount <> 2 then
    raise EArgumentException.Create('Use catalog.fixture <fresh-repo-root> <receipt.json>');
  GRoot := IncludeTrailingPathDelimiter(ExpandFileName(ParamStr(1)));
  LReceipt := ExpandFileName(ParamStr(2));
  Require(DirectoryExists(GRoot), 'repository exists');
  Require(not DirectoryExists(GRoot + 'research'), 'fresh repository has no research corpus');
  LDatabase := GRoot + 'build' + DirectorySeparator + 'parkinsons-oracle' +
    DirectorySeparator + 'catalog.sqlite3';
  Require(not FileExists(LDatabase), 'fresh repository has no catalog database');
  Require(ForceDirectories(ExtractFileDir(LDatabase)), 'owned database directory');
  Put(SourcePath, 'Title: Maintainer publication identity fixture'#10 +
    'PMID: 85000001'#10'PMCID: PMC85000001'#10'DOI: 10.9999/maintainer.fixture'#10 +
    'Source: https://example.invalid/maintainer-fixture'#10 +
    'Publication date: 2020-01-01'#10'Text coverage: Synthetic validation fixture'#10#10 +
    'nativefixturematch alphaone'#10);
  Put(EditPath, OriginalEdit);
  Put(DeletePath, 'nativefixturematch gammathree');
  LPageText := UTF8String(StringOfChar('a', 16383)) + UTF8String('😀') + ' finalpage';
  Put(PagePath, LPageText);
  LTerms := '';
  for LIndex := 0 to 8191 do
  begin
    if LIndex > 0 then
      LTerms := LTerms + ' ';
    LTerms := LTerms + 'reviewtoken' + UTF8String(Format('%.5d', [LIndex]));
  end;
  Put(TermsPath, LTerms);
  Put('research/2020-2024/Source-Text/ignored.bin', 'ordinary ignored binary extension');
  LCatalog := TResearchCatalog.Create(GRoot, LDatabase);
  try
    LCatalog.Refresh;
    LCount := Snapshot(LCatalog, LInitial);
    Require((LCount = 5) and (LInitial > 0), 'fresh regular-file inventory');
    CheckIdentifiers(LCatalog);
    CheckSearchPages(LCatalog);
    CheckSourcePages(LCatalog, LPageText);
    LCatalog.Refresh;
    Require((Snapshot(LCatalog, LCurrent) = 5) and (LCurrent = LInitial),
      'unchanged refresh retains revision');
  finally
    LCatalog.Free;
  end;
  LCatalog := TResearchCatalog.Create(GRoot, LDatabase);
  try
    Require((Snapshot(LCatalog, LCurrent) = 5) and (LCurrent = LInitial),
      'reopen retains catalog identity and revision');
    CheckIdentifiers(LCatalog);
    Put(EditPath, 'nativefixturematch deltafour longer ordinary edited text');
    LRejected := False;
    try
      LPage := LCatalog.ReadSource(EditPath, 0);
      LPage.Free;
    except
      on ESourceReadError do
        LRejected := True;
    end;
    Require(LRejected, 'ordinary edit makes old source snapshot stale');
    LCatalog.Refresh;
    Require((Count(LCatalog, 'betatwo') = 0) and (Count(LCatalog, 'deltafour') = 1),
      'ordinary edit refresh replaces indexed text');
    Require(DeleteFile(PhysicalPath(DeletePath)), 'remove owned regular fixture file');
    LCatalog.Refresh;
    Require((Count(LCatalog, 'gammathree') = 0) and
      (Count(LCatalog, 'nativefixturematch') = 2), 'ordinary delete refresh removes indexed text');
    Require((Snapshot(LCatalog, LCurrent) = 4) and (LCurrent > LInitial),
      'final regular-file inventory');
    LResult := TJSONObject.Create(['passed', True, 'corpus_complete', False,
      'initial_revision', LInitial, 'final_revision', LCurrent,
      'final_document_count', 4, 'final_search_matches', 2,
      'source_path', SourcePath, 'page_path', PagePath,
      'checks', GChecks.Clone]);
    try
      LBytes := UTF8String(LResult.AsJSON);
      LOutput := TFileStream.Create(LReceipt, fmCreate);
      try
        LOutput.WriteBuffer(LBytes[1], Length(LBytes));
      finally
        LOutput.Free;
      end;
      WriteLn(LResult.AsJSON);
    finally
      LResult.Free;
    end;
  finally
    LCatalog.Free;
  end;
end;

begin
  {$IFDEF LINUX}
  AllowDirectorySeparators := [DirectorySeparator];
  SetMultiByteFileSystemCodePage(CP_UTF8);
  SetMultiByteRTLFileSystemCodePage(CP_UTF8);
  {$ENDIF}
  SetMultiByteConversionCodePage(CP_UTF8);
  SetTextCodePage(Output, CP_UTF8);
  SetTextCodePage(StdErr, CP_UTF8);
  GChecks := TJSONArray.Create;
  try
    try
      Run;
    except
      on LException: Exception do
      begin
        WriteLn(StdErr, LException.Message);
        ExitCode := 1;
      end;
    end;
  finally
    GChecks.Free;
  end;
end.
