program PresentCatalogReview;
{$mode delphi}
{$H+}
{$codepage utf8}
uses Classes, SysUtils, fpjson, jsonparser, parkinsonsoracle.catalog;
var
  Catalog: TResearchCatalog;
  Input: TJSONData;
  ResultData: TJSONObject;
  InputStream: TFileStream;
  Command, Argument, Terms, Kind, Path: String;
begin
  Catalog := nil;
  Input := nil;
  ResultData := nil;
  try
    if ParamCount < 3 then
      raise Exception.Create('Use <repo> <isolated-db> <index|status|find|search|read> [JSON or @JSON-file]');
    Command := ParamStr(3);
    Catalog := TResearchCatalog.Create(ParamStr(1), ParamStr(2));
    if ParamCount >= 4 then
    begin
      Argument := ParamStr(4);
      if (Argument <> '') and (Argument[1] = '@') then
      begin
        InputStream := TFileStream.Create(Copy(Argument, 2, MaxInt), fmOpenRead or fmShareDenyNone);
        try
          Input := GetJSON(InputStream);
        finally
          InputStream.Free;
        end;
      end
      else Input := GetJSON(Argument);
    end;
    if Command = 'index' then
    begin
      Catalog.Refresh;
      ResultData := Catalog.Status;
    end
    else if Command = 'status' then ResultData := Catalog.Status
    else if Command = 'find' then
    begin
      if (Input = nil) or (Input.JSONType <> jtArray) then
        raise Exception.Create('find requires an identifier JSON array');
      ResultData := Catalog.FindSources(TJSONArray(Input));
    end
    else if Command = 'search' then
    begin
      if (Input = nil) or (Input.JSONType <> jtObject) then
        raise Exception.Create('search requires a JSON object');
      Terms := TJSONObject(Input).Get('terms', '');
      Kind := TJSONObject(Input).Get('source_kind', 'all');
      ResultData := Catalog.Search(Terms, TJSONObject(Input).Get('period', ''),
        TJSONObject(Input).Get('offset', 0), TJSONObject(Input).Get('limit', 100), Kind);
    end
    else if Command = 'read' then
    begin
      if (Input = nil) or (Input.JSONType <> jtObject) then
        raise Exception.Create('read requires a JSON object');
      Path := TJSONObject(Input).Get('path', '');
      ResultData := Catalog.ReadSource(Path, TJSONObject(Input).Get('offset', Int64(0)));
    end
    else raise Exception.Create('Unknown command');
    WriteLn(ResultData.AsJSON);
  finally
    ResultData.Free;
    Input.Free;
    Catalog.Free;
  end;
end.
