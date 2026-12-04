{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
unit parkinsonsoracle.posix;

{$mode delphi}
{$H+}
{$B-}
{$codepage utf8}

{$ifndef LINUX}
  {$fatal This descriptor implementation is for Linux only.}
{$endif}
{$ifndef CPUX86_64}
  {$fatal This implementation requires the reviewed Linux x86_64 ABI.}
{$endif}

interface

uses
  SysUtils, Classes, BaseUnix, ctypes;

type
  TCatalogFileInfo = BaseUnix.Stat;
  EPosixCatalogReadError = class(EReadError);

function CatalogFileStamp(const AInfo: TCatalogFileInfo): Int64;
function FileInfoMatches(const AInfo: TCatalogFileInfo;
  ABytes, AMTime: Int64): Boolean; overload;
function FileInfoMatches(const ABefore, AAfter: TCatalogFileInfo): Boolean; overload;
function CheckedPosixBody(const APath: UnicodeString; ABytes, AMTime: Int64;
  APrefixBytes: Integer = 0): UTF8String;
function OpenPosixSource(const ARoot, ASuffix: UnicodeString): THandle;
function PosixSourceInfo(AHandle: THandle): TCatalogFileInfo;
procedure ClosePosixHandle(AHandle: THandle);

implementation

uses
  parkinsonsoracle.compat;

const
  NanosecondsPerSecond = Int64(1000000000);
  { Linux x86_64 O_CLOEXEC. FPC 3.2.2 does not export it on every target. }
  LinuxCloseOnExec = cint($00080000);

function LibcOpenAt(AParent: cint; AName: PAnsiChar; AFlags: cint): cint;
  cdecl; external 'c' name 'openat';

procedure ReadFailure(const AReason: String);
begin
  raise EPosixCatalogReadError.Create(AReason);
end;

function CatalogFileStamp(const AInfo: TCatalogFileInfo): Int64;
var
  LRawSeconds: QWord;
  LSeconds, LNanos, LBase: Int64;
begin
  { FPC 3.2.2 declares the kernel's signed seconds as QWord on x86_64.
    Convert without relying on an unchecked unsigned-to-signed cast. }
  LRawSeconds := QWord(AInfo.st_mtime);
  if LRawSeconds <= QWord(High(Int64)) then
    LSeconds := Int64(LRawSeconds)
  else
    LSeconds := -1 - Int64(High(QWord) - LRawSeconds);
  if QWord(AInfo.st_mtime_nsec) >= QWord(NanosecondsPerSecond) then
    ReadFailure('The source has an invalid modification timestamp.');
  LNanos := Int64(AInfo.st_mtime_nsec);
  if (LSeconds > High(Int64) div NanosecondsPerSecond) or
    (LSeconds < Low(Int64) div NanosecondsPerSecond) then
    ReadFailure('The source timestamp is outside the supported range.');
  LBase := LSeconds * NanosecondsPerSecond;
  if LBase > High(Int64) - LNanos then
    ReadFailure('The source timestamp is outside the supported range.');
  Result := LBase + LNanos;
end;

function FileInfoMatches(const AInfo: TCatalogFileInfo;
  ABytes, AMTime: Int64): Boolean;
begin
  Result := ((AInfo.st_mode and S_IFMT) = S_IFREG) and
    (AInfo.st_nlink = 1) and (ABytes >= 0) and
    (AInfo.st_size = ABytes) and (CatalogFileStamp(AInfo) = AMTime);
end;

function FileInfoMatches(const ABefore, AAfter: TCatalogFileInfo): Boolean;
begin
  Result := ((ABefore.st_mode and S_IFMT) = S_IFREG) and
    ((AAfter.st_mode and S_IFMT) = S_IFREG) and
    (ABefore.st_nlink = 1) and (AAfter.st_nlink = 1) and
    (ABefore.st_dev = AAfter.st_dev) and
    (ABefore.st_ino = AAfter.st_ino) and
    (ABefore.st_mode = AAfter.st_mode) and
    (ABefore.st_uid = AAfter.st_uid) and
    (ABefore.st_gid = AAfter.st_gid) and
    (ABefore.st_size = AAfter.st_size) and
    (ABefore.st_mtime = AAfter.st_mtime) and
    (ABefore.st_mtime_nsec = AAfter.st_mtime_nsec) and
    (ABefore.st_ctime = AAfter.st_ctime) and
    (ABefore.st_ctime_nsec = AAfter.st_ctime_nsec);
end;

procedure ClosePosixHandle(AHandle: THandle);
begin
  { On Linux close must not be retried after EINTR: the descriptor may already
    have been released and reused. Cleanup must not hide an earlier read error. }
  if AHandle >= 0 then
    fpClose(cint(AHandle));
end;

function PosixSourceInfo(AHandle: THandle): TCatalogFileInfo;
begin
  if (AHandle < 0) or (fpFStat(cint(AHandle), Result) <> 0) then
    ReadFailure('Cannot verify the indexed source.');
  if ((Result.st_mode and S_IFMT) <> S_IFREG) or
    (Result.st_nlink <> 1) or (Result.st_size < 0) then
    ReadFailure('The indexed source is not a single-link regular file.');
  if (QWord(Result.st_mtime_nsec) >= QWord(NanosecondsPerSecond)) or
    (QWord(Result.st_ctime_nsec) >= QWord(NanosecondsPerSecond)) then
    ReadFailure('The indexed source has invalid timestamps.');
end;

procedure ValidateUnicodePath(const APath: UnicodeString);
var
  LIndex, LCode: Integer;
begin
  LIndex := 1;
  while LIndex <= Length(APath) do
  begin
    LCode := Ord(APath[LIndex]);
    if LCode = 0 then
      ReadFailure('The source path contains an invalid character.');
    if (LCode >= $D800) and (LCode <= $DBFF) then
    begin
      if LIndex = Length(APath) then
        ReadFailure('The source path is not valid Unicode.');
      Inc(LIndex);
      LCode := Ord(APath[LIndex]);
      if (LCode < $DC00) or (LCode > $DFFF) then
        ReadFailure('The source path is not valid Unicode.');
    end
    else if (LCode >= $DC00) and (LCode <= $DFFF) then
      ReadFailure('The source path is not valid Unicode.');
    Inc(LIndex);
  end;
end;

function NextComponent(const APath: UnicodeString; var AIndex: Integer;
  out AComponent: UnicodeString): Boolean;
var
  LStart: Integer;
begin
  Result := AIndex <= Length(APath);
  if not Result then
    Exit;
  LStart := AIndex;
  while (AIndex <= Length(APath)) and (APath[AIndex] <> '/') do
    Inc(AIndex);
  AComponent := Copy(APath, LStart, AIndex - LStart);
  if (AComponent = '') or (AComponent = '.') or (AComponent = '..') then
    ReadFailure('The source path is not a canonical relative path.');
  if AIndex <= Length(APath) then
    Inc(AIndex);
end;

procedure RequireDirectory(AHandle: cint);
var
  LInfo: TCatalogFileInfo;
begin
  if (fpFStat(AHandle, LInfo) <> 0) or
    ((LInfo.st_mode and S_IFMT) <> S_IFDIR) then
    ReadFailure('Cannot verify a source directory.');
end;

function OpenChild(AParent: cint; const AComponent: UnicodeString;
  ADirectory: Boolean): cint;
var
  LName: UTF8String;
  LFlags: cint;
  LInfo: TCatalogFileInfo;
begin
  LName := UTF8Encode(AComponent);
  LFlags := O_RDONLY or O_NOFOLLOW or LinuxCloseOnExec;
  if ADirectory then
    LFlags := LFlags or O_DIRECTORY
  else
    { Do not block on a FIFO or acquire a controlling terminal before the
      descriptor's regular-file check. These flags do not change regular reads. }
    LFlags := LFlags or O_NONBLOCK or O_NOCTTY;
  Result := LibcOpenAt(AParent, PAnsiChar(LName), LFlags);
  if Result < 0 then
    ReadFailure('Cannot open the source without following filesystem links.');
  try
    if ADirectory then
      RequireDirectory(Result)
    else
      LInfo := PosixSourceInfo(THandle(Result));
  except
    ClosePosixHandle(THandle(Result));
    raise;
  end;
end;

function OpenRootDirectory(const ARoot: UnicodeString): cint;
var
  LIndex: Integer;
  LChild: cint;
  LComponent: UnicodeString;
  LSlash: UTF8String;
begin
  ValidateUnicodePath(ARoot);
  if (ARoot = '') or (ARoot[1] <> '/') then
    ReadFailure('The research root must be an absolute Linux path.');
  LSlash := '/';
  Result := fpOpen(PAnsiChar(LSlash),
    O_RDONLY or O_DIRECTORY or O_NOFOLLOW or LinuxCloseOnExec);
  if Result < 0 then
    ReadFailure('Cannot open the filesystem root.');
  try
    RequireDirectory(Result);
    LIndex := 2;
    while NextComponent(ARoot, LIndex, LComponent) do
    begin
      LChild := OpenChild(Result, LComponent, True);
      ClosePosixHandle(THandle(Result));
      Result := LChild;
    end;
  except
    ClosePosixHandle(THandle(Result));
    raise;
  end;
end;

function OpenPosixSource(const ARoot, ASuffix: UnicodeString): THandle;
var
  LParent, LChild: cint;
  LIndex: Integer;
  LComponent: UnicodeString;
  LDirectory: Boolean;
begin
  ValidateUnicodePath(ASuffix);
  if (ASuffix = '') or (ASuffix[1] = '/') or
    (ASuffix[Length(ASuffix)] = '/') then
    ReadFailure('Use an exact relative source file path.');
  LParent := OpenRootDirectory(ARoot);
  try
    LIndex := 1;
    while NextComponent(ASuffix, LIndex, LComponent) do
    begin
      LDirectory := LIndex <= Length(ASuffix);
      LChild := OpenChild(LParent, LComponent, LDirectory);
      if not LDirectory then
      begin
        Result := THandle(LChild);
        Exit;
      end;
      ClosePosixHandle(THandle(LParent));
      LParent := LChild;
    end;
    ReadFailure('The source path did not name a file.');
    Result := THandle(-1);
  finally
    ClosePosixHandle(THandle(LParent));
  end;
end;

function Continuation(AByte: AnsiChar): Boolean;
begin
  Result := (Ord(AByte) and $C0) = $80;
end;

function CompletePrefixLength(const AText: UTF8String;
  ARequiredBytes: Integer; AAtEnd: Boolean): Integer;
var
  LLead, LHave, LNeed, LFirst: Integer;
begin
  Result := Length(AText);
  if (Result = 0) or AAtEnd then
    Exit;
  LLead := Result;
  while (LLead > 0) and Continuation(AText[LLead]) do
    Dec(LLead);
  if LLead = 0 then
    Exit; { The shared strict validator rejects a leading continuation run. }
  LFirst := Ord(AText[LLead]);
  LNeed := 1;
  if (LFirst >= $C2) and (LFirst <= $DF) then
    LNeed := 2
  else if (LFirst >= $E0) and (LFirst <= $EF) then
    LNeed := 3
  else if (LFirst >= $F0) and (LFirst <= $F4) then
    LNeed := 4;
  LHave := Result - LLead + 1;
  if LHave < LNeed then
  begin
    if LLead <= ARequiredBytes then
      ReadFailure('The research text contains incomplete UTF-8.');
    Result := LLead - 1;
  end;
end;

function CheckedPosixBody(const APath: UnicodeString; ABytes, AMTime: Int64;
  APrefixBytes: Integer): UTF8String;
var
  LHandle: THandle;
  LBefore, LAfter: TCatalogFileInfo;
  LWanted, LTarget, LRead, LCheck: Integer;
  LReadNow: Int64;
  LBody: UTF8String;
begin
  Result := '';
  if (ABytes < 0) or (ABytes > High(Integer) - 1) or (APrefixBytes < 0) then
    ReadFailure('File exceeds the supported single-document byte size.');
  ValidateUnicodePath(APath);
  if (APath = '') or (APath[1] <> '/') then
    ReadFailure('Research text must use an absolute Linux path.');
  LHandle := OpenPosixSource('/', Copy(APath, 2, MaxInt));
  try
    LBefore := PosixSourceInfo(LHandle);
    if not FileInfoMatches(LBefore, ABytes, AMTime) then
      ReadFailure('File changed before read.');
    LWanted := Integer(ABytes);
    if (APrefixBytes > 0) and (APrefixBytes < LWanted) then
      LWanted := APrefixBytes;
    LTarget := LWanted;
    { A cached prefix may end mid-character. Read at most three additional
      bytes to validate the whole character without changing returned bytes. }
    if (APrefixBytes > 0) and (ABytes - LTarget > 0) then
    begin
      if ABytes - LTarget > 3 then
        Inc(LTarget, 3)
      else
        LTarget := Integer(ABytes);
    end;
    SetLength(LBody, LTarget);
    LRead := 0;
    while LRead < LTarget do
    begin
      LReadNow := fpRead(cint(LHandle), LBody[LRead + 1], LTarget - LRead);
      if LReadNow < 0 then
      begin
        if fpGetErrno = ESysEINTR then
          Continue;
        ReadFailure('Cannot read the research text.');
      end;
      if (LReadNow = 0) or (LReadNow > LTarget - LRead) then
        ReadFailure('Research text ended before its indexed byte size.');
      Inc(LRead, Integer(LReadNow));
    end;
    LAfter := PosixSourceInfo(LHandle);
    if not FileInfoMatches(LAfter, ABytes, AMTime) or
      not FileInfoMatches(LBefore, LAfter) then
      ReadFailure('File changed during read.');
  finally
    ClosePosixHandle(LHandle);
  end;
  if Pos(#0, LBody) <> 0 then
    ReadFailure('Embedded NUL in a research text file.');
  LCheck := CompletePrefixLength(LBody, LWanted, LTarget = ABytes);
  try
    if LCheck > 0 then
      RequireValidUtf8(RawByteString(Copy(LBody, 1, LCheck)));
  except
    on EConvertError do
      ReadFailure('The research text is not valid UTF-8.');
  end;
  Result := Copy(LBody, 1, LWanted);
end;

end.