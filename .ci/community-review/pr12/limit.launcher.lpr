{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
program MaintainerLimitLauncher;
{$mode delphi}{$H+}
{$IFNDEF LINUX}{$FATAL This launcher is Linux-only}{$ENDIF}
uses Classes, SysUtils, Dynlibs, Process;
type
  TLimit = record
    Current: QWord;
    Maximum: QWord;
  end;
  TLimitCall = function(AResource: LongInt; ALimit: Pointer): LongInt; cdecl;
var
  LLibc: TLibHandle;
  LGet, LSet: TLimitCall;
  LLimit: TLimit;
  LProcess: TProcess;
  LIndex: Integer;
begin
  try
    if (ParamCount < 1) or (SizeOf(Pointer) <> 8) then
      raise EArgumentException.Create('Use limit.launcher <executable> [arguments] on Linux x86_64');
    LLibc := LoadLibrary('libc.so.6');
    if LLibc = NilHandle then
      raise Exception.Create('Cannot load system libc');
    try
      LGet := TLimitCall(GetProcedureAddress(LLibc, 'getrlimit'));
      LSet := TLimitCall(GetProcedureAddress(LLibc, 'setrlimit'));
      if not Assigned(LGet) or not Assigned(LSet) then
        raise Exception.Create('System resource-limit API is unavailable');
      if LGet(7, @LLimit) <> 0 then
        raise Exception.Create('Cannot read RLIMIT_NOFILE');
      if LLimit.Maximum < 64 then
        raise Exception.Create('Host hard descriptor limit is below 64');
      LLimit.Current := 64;
      if LSet(7, @LLimit) <> 0 then
        raise Exception.Create('Cannot set RLIMIT_NOFILE to 64');
      if (LGet(7, @LLimit) <> 0) or (LLimit.Current <> 64) then
        raise Exception.Create('Descriptor limit verification failed');
      WriteLn(StdErr, 'Maintainer launcher verified RLIMIT_NOFILE=64');
      LProcess := TProcess.Create(nil);
      try
        LProcess.Executable := ParamStr(1);
        for LIndex := 2 to ParamCount do
          LProcess.Parameters.Add(ParamStr(LIndex));
        LProcess.Options := [poWaitOnExit];
        LProcess.Execute;
        ExitCode := LProcess.ExitStatus;
      finally
        LProcess.Free;
      end;
    finally
      UnloadLibrary(LLibc);
    end;
  except
    on LException: Exception do
    begin
      WriteLn(StdErr, LException.Message);
      ExitCode := 1;
    end;
  end;
end.
