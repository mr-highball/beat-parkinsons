{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
program MaintainerSqliteAbi;
{$mode delphi}{$H+}{$codepage utf8}
uses
  {$IFDEF UNIX}cwstring,{$ENDIF}
  {$IFDEF WINDOWS}Windows,{$ENDIF}
  Classes, SysUtils, Dynlibs, fpjson;

type
  {$IFDEF WINDOWS}{$CALLING STDCALL}{$ELSE}{$CALLING CDECL}{$ENDIF}
  TVersionNumber = function: LongInt;
  TVersionText = function: PAnsiChar;
  TOpen = function(AName: PAnsiChar; ADatabase: PPointer;
    AFlags: LongInt; AVfs: PAnsiChar): LongInt;
  TDbCode = function(ADatabase: Pointer): LongInt;
  TExec = function(ADatabase: Pointer; ASql: PAnsiChar;
    ACallback, AContext, AError: Pointer): LongInt;
  TPrepare = function(ADatabase: Pointer; ASql: PAnsiChar; ABytes: LongInt;
    AStatement: PPointer; ATail: Pointer): LongInt;
  TStmtCode = function(AStatement: Pointer): LongInt;
  TBindText = function(AStatement: Pointer; AIndex: LongInt; AText: PAnsiChar;
    ABytes: LongInt; ADestructor: Pointer): LongInt;
  TBindInt64 = function(AStatement: Pointer; AIndex: LongInt; AValue: Int64): LongInt;
  TColumnInt64 = function(AStatement: Pointer; AIndex: LongInt): Int64;
  TColumnBytes = function(AStatement: Pointer; AIndex: LongInt): LongInt;
  TColumnText = function(AStatement: Pointer; AIndex: LongInt): PAnsiChar;
  TErrorText = function(ADatabase: Pointer): PAnsiChar;
  {$CALLING DEFAULT}
  {$IFDEF LINUX}
  TDlInfo = record
    FileName: PAnsiChar;
    BaseAddress: Pointer;
    SymbolName: PAnsiChar;
    SymbolAddress: Pointer;
  end;
  TDlAddr = function(AAddress: Pointer; AInfo: Pointer): LongInt; cdecl;
  {$ENDIF}

const
  TestNumber: Int64 = 4294967297;
  TestText: UTF8String = 'café 😀';
var
  GLibrary: TLibHandle;
  GDatabase: Pointer;
  GVersionNumber: TVersionNumber;
  GVersionText: TVersionText;
  GSourceId: TVersionText;
  GOpen: TOpen;
  GClose: TDbCode;
  GExec: TExec;
  GPrepare: TPrepare;
  GStep: TStmtCode;
  GFinalize: TStmtCode;
  GReset: TStmtCode;
  GClear: TStmtCode;
  GBindText: TBindText;
  GBindInt64: TBindInt64;
  GColumnInt64: TColumnInt64;
  GColumnBytes: TColumnBytes;
  GColumnText: TColumnText;
  GErrorText: TErrorText;
  GChecks: Integer;

procedure Require(ACondition: Boolean; const AMessage: String);
begin
  if not ACondition then
    raise Exception.Create(AMessage);
  Inc(GChecks);
end;

function Symbol(const AName: String): Pointer;
begin
  Result := GetProcedureAddress(GLibrary, AName);
  if Result = nil then
    raise Exception.Create('Missing system SQLite symbol: ' + AName);
end;

procedure Check(ACode: LongInt);
begin
  if ACode <> 0 then
    raise Exception.CreateFmt('SQLite result %d: %s',
      [ACode, String(UTF8String(GErrorText(GDatabase)))]);
end;

procedure Sql(const AText: UTF8String);
begin
  Check(GExec(GDatabase, PAnsiChar(AText), nil, nil, nil));
end;

function Prepare(const ASql: UTF8String): Pointer;
begin
  Result := nil;
  Check(GPrepare(GDatabase, PAnsiChar(ASql), Length(ASql), @Result, nil));
end;

function Scalar(const ASql: UTF8String): Int64;
var
  LStatement: Pointer;
begin
  LStatement := Prepare(ASql);
  try
    Require(GStep(LStatement) = 100, 'Scalar statement did not return a row');
    Result := GColumnInt64(LStatement, 0);
    Require(GStep(LStatement) = 101, 'Scalar statement returned an extra row');
  finally
    Check(GFinalize(LStatement));
  end;
end;

function LibraryPath: String;
{$IFDEF WINDOWS}
var
  LBuffer: array[0..32767] of WideChar;
  LLength: DWORD;
begin
  LLength := GetModuleFileNameW(HMODULE(GLibrary), @LBuffer[0], Length(LBuffer));
  Require((LLength > 0) and (LLength < Length(LBuffer)), 'Cannot identify loaded SQLite DLL');
  SetString(Result, PWideChar(@LBuffer[0]), LLength);
end;
{$ELSE}
var
  LLibc: TLibHandle;
  LAddress: TDlAddr;
  LInfo: TDlInfo;
begin
  LLibc := LoadLibrary('libc.so.6');
  Require(LLibc <> NilHandle, 'Cannot inspect loaded libc');
  try
    LAddress := TDlAddr(GetProcedureAddress(LLibc, 'dladdr'));
    Require(Assigned(LAddress), 'System libc has no dladdr');
    FillChar(LInfo, SizeOf(LInfo), 0);
    Require((LAddress(Symbol('sqlite3_libversion_number'), @LInfo) <> 0) and
      (LInfo.FileName <> nil), 'Cannot identify loaded SQLite shared library');
    Result := String(UTF8String(LInfo.FileName));
  finally
    UnloadLibrary(LLibc);
  end;
end;
{$ENDIF}

procedure BindRoundTrip;
var
  LStatement: Pointer;
  LInput, LRead: UTF8String;
begin
  Sql('CREATE TABLE abi_probe (number INTEGER NOT NULL, body TEXT NOT NULL)');
  LStatement := Prepare('INSERT INTO abi_probe VALUES (?1,?2)');
  try
    LInput := TestText;
    UniqueString(LInput);
    Check(GBindInt64(LStatement, 1, TestNumber));
    Check(GBindText(LStatement, 2, PAnsiChar(LInput), Length(LInput), Pointer(PtrInt(-1))));
    LInput[1] := 'X';
    LInput := '';
    Require(GStep(LStatement) = 101, 'Prepared insert failed');
    Check(GReset(LStatement));
    Check(GClear(LStatement));
  finally
    Check(GFinalize(LStatement));
  end;
  LStatement := Prepare('SELECT number,body FROM abi_probe');
  try
    Require(GStep(LStatement) = 100, 'Prepared select failed');
    Require(GColumnInt64(LStatement, 0) = TestNumber, 'Int64 ABI round trip failed');
    SetString(LRead, GColumnText(LStatement, 1), GColumnBytes(LStatement, 1));
    Require(LRead = TestText, 'UTF-8 bytes or SQLITE_TRANSIENT round trip failed');
    Require(GStep(LStatement) = 101, 'Prepared select returned extra rows');
  finally
    Check(GFinalize(LStatement));
  end;
end;

procedure Run;
var
  LName: UnicodeString;
  LResult: TJSONObject;
  LCode: LongInt;
  {$IFDEF WINDOWS}
  LBuffer: array[0..32767] of WideChar;
  LLength: UINT;
  {$ENDIF}
begin
  {$IFDEF WINDOWS}
  LLength := GetSystemDirectoryW(@LBuffer[0], Length(LBuffer));
  Require((LLength > 0) and (LLength < Length(LBuffer)), 'Cannot identify Windows system directory');
  SetString(LName, PWideChar(@LBuffer[0]), LLength);
  LName := IncludeTrailingPathDelimiter(LName) + 'winsqlite3.dll';
  {$ELSE}
  {$IFNDEF LINUX}{$FATAL This fixture supports only Linux and Windows}{$ENDIF}
  LName := 'libsqlite3.so.0';
  {$ENDIF}
  GLibrary := LoadLibrary(String(LName));
  Require(GLibrary <> NilHandle, 'Cannot load the selected system SQLite library');
  try
    GVersionNumber := TVersionNumber(Symbol('sqlite3_libversion_number'));
    GVersionText := TVersionText(Symbol('sqlite3_libversion'));
    GSourceId := TVersionText(Symbol('sqlite3_sourceid'));
    GOpen := TOpen(Symbol('sqlite3_open_v2'));
    GClose := TDbCode(Symbol('sqlite3_close'));
    GExec := TExec(Symbol('sqlite3_exec'));
    GPrepare := TPrepare(Symbol('sqlite3_prepare_v2'));
    GStep := TStmtCode(Symbol('sqlite3_step'));
    GFinalize := TStmtCode(Symbol('sqlite3_finalize'));
    GReset := TStmtCode(Symbol('sqlite3_reset'));
    GClear := TStmtCode(Symbol('sqlite3_clear_bindings'));
    GBindText := TBindText(Symbol('sqlite3_bind_text'));
    GBindInt64 := TBindInt64(Symbol('sqlite3_bind_int64'));
    GColumnInt64 := TColumnInt64(Symbol('sqlite3_column_int64'));
    GColumnBytes := TColumnBytes(Symbol('sqlite3_column_bytes'));
    GColumnText := TColumnText(Symbol('sqlite3_column_text'));
    GErrorText := TErrorText(Symbol('sqlite3_errmsg'));
    Require(GVersionNumber() >= 3043000, 'SQLite 3.43 or later is required');
    GDatabase := nil;
    LCode := GOpen(':memory:', @GDatabase, 6, nil);
    try
      Check(LCode);
      BindRoundTrip;
      Sql('CREATE VIRTUAL TABLE ft USING fts5(body,content='''',contentless_delete=1)');
      Sql('INSERT INTO ft(rowid,body) VALUES(4294967297,''alpha'')');
      Require(Scalar('SELECT rowid FROM ft WHERE ft MATCH ''alpha''') = TestNumber,
        'FTS5 insert/MATCH failed');
      Sql('UPDATE ft SET body=''beta'' WHERE rowid=4294967297');
      Require(Scalar('SELECT count(*) FROM ft WHERE ft MATCH ''alpha''') = 0,
        'FTS5 update retained the old term');
      Require(Scalar('SELECT rowid FROM ft WHERE ft MATCH ''beta''') = TestNumber,
        'FTS5 update omitted the new term');
      Sql('INSERT OR REPLACE INTO ft(rowid,body) VALUES(4294967297,''gamma'')');
      Require(Scalar('SELECT count(*) FROM ft WHERE ft MATCH ''beta''') = 0,
        'FTS5 replace retained the old term');
      Require(Scalar('SELECT rowid FROM ft WHERE ft MATCH ''gamma''') = TestNumber,
        'FTS5 replace omitted the new term');
      Sql('DELETE FROM ft WHERE rowid=4294967297');
      Require(Scalar('SELECT count(*) FROM ft WHERE ft MATCH ''gamma''') = 0,
        'FTS5 delete failed');
      Require(GExec(GDatabase, 'THIS IS NOT SQL', nil, nil, nil) <> 0,
        'Expected SQL error was not reported');
      Require((GErrorText(GDatabase) <> nil) and (GErrorText(GDatabase)^ <> #0),
        'Expected SQL error has no diagnostic');
      LResult := TJSONObject.Create(['passed', True, 'check_count', GChecks,
        'sqlite_version_number', GVersionNumber(), 'sqlite_version', UTF8String(GVersionText()),
        'sqlite_source_id', UTF8String(GSourceId()), 'loaded_library', LibraryPath,
        'int64_roundtrip', True, 'utf8_transient_roundtrip', True,
        'contentless_delete_insert_match_update_replace_delete', True,
        'pointer_bytes', SizeOf(Pointer)]);
      try
        WriteLn(LResult.AsJSON);
      finally
        LResult.Free;
      end;
    finally
      if GDatabase <> nil then
      begin
        LCode := GClose(GDatabase);
        GDatabase := nil;
        Require(LCode = 0, 'SQLite close failed');
      end;
    end;
  finally
    UnloadLibrary(GLibrary);
  end;
end;

begin
  SetMultiByteConversionCodePage(CP_UTF8);
  SetTextCodePage(Output, CP_UTF8);
  SetTextCodePage(StdErr, CP_UTF8);
  try
    Run;
  except
    on LException: Exception do
    begin
      WriteLn(StdErr, LException.Message);
      ExitCode := 1;
    end;
  end;
end.
