{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
program MaintainerNewsReferences;
{$mode delphi}{$H+}{$codepage utf8}
uses
  {$IFDEF UNIX}cwstring,{$ENDIF}
  Classes, SysUtils, fpjson, parkinsonsoracle.news;
var
  LCatalog: TNewsCatalog;
  LPaths: TStringList;
  LJson: TJSONArray;
  LArticle: TNewsArticle;
  LIndex, LReference: Integer;
  LPath: String;
begin
  SetMultiByteConversionCodePage(CP_UTF8);
  SetTextCodePage(Output, CP_UTF8);
  SetTextCodePage(StdErr, CP_UTF8);
  try
    if ParamCount <> 1 then
      raise EArgumentException.Create('Use news.references <reviewed-subject-root>');
    LCatalog := TNewsCatalog.Create;
    LPaths := TStringList.Create;
    LJson := TJSONArray.Create;
    try
      LPaths.CaseSensitive := True;
      LPaths.Sorted := True;
      LPaths.Duplicates := dupIgnore;
      LCatalog.LoadFromDirectory(IncludeTrailingPathDelimiter(ParamStr(1)) +
        'news' + DirectorySeparator + 'articles');
      if LCatalog.Count < 2 then
        raise EConvertError.Create('The reviewed news catalog is incomplete');
      for LIndex := 0 to LCatalog.Count - 1 do
      begin
        LArticle := LCatalog[LIndex];
        for LReference := 0 to High(LArticle.References) do
        begin
          LPath := LArticle.References[LReference].ArchivePath;
          if LPath <> '' then
            LPaths.Add(LPath);
        end;
      end;
      if LPaths.Count = 0 then
        raise EConvertError.Create('The reviewed news catalog has no archive references');
      for LPath in LPaths do
        LJson.Add(LPath);
      WriteLn(LJson.AsJSON);
    finally
      LJson.Free;
      LPaths.Free;
      LCatalog.Free;
    end;
  except
    on LException: Exception do
    begin
      WriteLn(StdErr, LException.Message);
      ExitCode := 1;
    end;
  end;
end.
