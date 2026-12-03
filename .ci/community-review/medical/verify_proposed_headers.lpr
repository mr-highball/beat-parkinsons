program VerifyProposedHeaders;
{$mode delphi}
{$H+}
{$codepage utf8}
uses SysUtils, fpjson, foodexperiment.archiveidentity;
var Results: TJSONArray;

procedure Verify(const ARelative, APmid, APmcid, ADoi: String);
var Identity: TArchiveIdentity;
begin
  Identity := ReadArchiveIdentity(IncludeTrailingPathDelimiter(ParamStr(1)) + ARelative);
  if (Identity.Pmid <> APmid) or (Identity.Pmcid <> APmcid) or
    (Identity.Doi <> ADoi) or (Identity.Source = '') or (Identity.Title = '') then
    raise Exception.Create('Proposed source identity mismatch: ' + ARelative);
  Results.Add(TJSONObject.Create(['path', ARelative, 'pmid', Identity.Pmid,
    'pmcid', Identity.Pmcid, 'doi', Identity.Doi, 'source', Identity.Source,
    'title', Identity.Title]));
end;

begin
  if ParamCount <> 1 then raise Exception.Create('Supply independent proposal root');
  Results := TJSONArray.Create;
  try
    Verify('research/2010-2014/Source-Text/2014-PMID25552576-Canning-Exercise-and-Falls.txt',
      '25552576', 'PMC4335992', '10.1212/wnl.0000000000001155');
    Verify('research/2015-2019/Source-Text/2019-PMID30944149-PDSAFE-Physiotherapy-and-Repeat-Falls.txt',
      '30944149', 'PMC6585265', '10.1136/jnnp-2018-319448');
    Verify('research/2025-2029/Source-Text/2025-PMID42634734-Zareie-Probiotic-Parkinson-Constipation-Trial.txt',
      '42634734', 'PMC13500074', '10.18502/cjn.v24i3.21596');
    WriteLn(TJSONObject.Create(['checks', 3, 'passed', True, 'corpus_complete', False,
      'scope', 'positive_header_fixture_only', 'results', Results]).AsJSON);
    Results := nil;
  finally
    Results.Free;
  end;
end.
