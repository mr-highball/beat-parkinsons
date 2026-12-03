{ Copyright (c) 2026 beat-parkinsons contributors. All rights reserved. }
unit parkinsonsoracle.news.evidence;

{$mode delphi}{$H+}{$codepage utf8}

interface

uses
  SysUtils, fpjson, parkinsonsoracle.news, parkinsonsoracle.recipes;

procedure ValidateNewsRecipeLinks(AArticle: TNewsArticle; ARecipes: TRecipeCatalog;
  const ARepository: String);
procedure ValidateNewsNoMatchEvidence(AArticle: TNewsArticle;
  const ASourceHash: String; AEvidence: TJSONObject);
function NewsArticleContentHash(const ASource: RawByteString): String;
function NewsArticleSourceHash(const ARepository: String;
  AArticle: TNewsArticle): String;

implementation

uses
  Classes, jsonparser, parkinsonsoracle.compat;

const
  CEvidenceSchema = 'parkinsons-cookbook-recipe-evidence-1';

procedure Invalid(const AMessage: String);
begin
  raise EConvertError.Create('News recipe evidence: ' + AMessage);
end;

function NormalizeTerm(const AValue: String): String;
var
  LIndex: Integer;
  LSpace: Boolean;
begin
  Result := '';
  LSpace := False;
  for LIndex := 1 to Length(AValue) do
    if AValue[LIndex] in [#9..#13, ' '] then
      LSpace := Length(Result) > 0
    else
    begin
      if LSpace then
        Result := Result + ' ';
      Result := Result + AValue[LIndex];
      LSpace := False;
    end;
  Result := LowerCase(Result);
end;

function IsHex(const AValue: String; ALength: Integer): Boolean;
var
  LIndex: Integer;
begin
  Result := False;
  if Length(AValue) <> ALength then
    Exit;
  for LIndex := 1 to Length(AValue) do
    if not (AValue[LIndex] in ['0'..'9', 'a'..'f', 'A'..'F']) then
      Exit;
  Result := True;
end;

procedure ValidateArticleIdentity(AArticle: TNewsArticle);
var
  LIndex: Integer;
begin
  if AArticle = nil then
    Invalid('article is required.');
  if (AArticle.Slug = '') or
    (NormalizeNewsSlug(AArticle.Slug) <> AArticle.Slug) then
    Invalid('article slug must already be normalized.');
  if not IsValidNewsDate(AArticle.Published) then
    Invalid('article published date must be a valid YYYY-MM-DD date.');
  for LIndex := 1 to Length(AArticle.Published) do
    if not (LIndex in [5, 8]) and
      not (AArticle.Published[LIndex] in ['0'..'9']) then
      Invalid('article published date must contain decimal date digits.');
end;

function NewsPath(const ARepository, ADirectory, AFileName: String): String;
begin
  if Trim(ARepository) = '' then
    Invalid('repository directory is required.');
  Result := IncludeTrailingPathDelimiter(ExpandFileName(ARepository)) +
    'news' + PathDelim + ADirectory + PathDelim + AFileName;
end;

function ReadUtf8Bytes(const AFileName: String): RawByteString;
var
  LStream: TFileStream;
begin
  try
    LStream := TFileStream.Create(AFileName, fmOpenRead or fmShareDenyNone);
    try
      if LStream.Size > High(SizeInt) then
        Invalid('file is too large: ' + AFileName);
      SetLength(Result, SizeInt(LStream.Size));
      if Length(Result) > 0 then
        LStream.ReadBuffer(Result[1], Length(Result));
    finally
      LStream.Free;
    end;
    RequireValidUtf8(Result);
  except
    on E: Exception do
      Invalid('cannot read UTF-8 file ' + AFileName + ': ' + E.Message);
  end;
end;

function NewsArticleContentHash(const ASource: RawByteString): String;
var
  LCanonical: RawByteString;
  LSourceIndex, LTargetIndex: SizeInt;
begin
  RequireValidUtf8(ASource);
  // Git may check out CRLF on Windows. Normalize only that byte pair; retain
  // every other byte, including lone CR, whitespace, front matter, and BOM.
  SetLength(LCanonical, Length(ASource));
  LSourceIndex := 1;
  LTargetIndex := 0;
  while LSourceIndex <= Length(ASource) do
  begin
    if (ASource[LSourceIndex] = #13) and
      (LSourceIndex < Length(ASource)) and
      (ASource[LSourceIndex + 1] = #10) then
      Inc(LSourceIndex);
    Inc(LTargetIndex);
    LCanonical[LTargetIndex] := ASource[LSourceIndex];
    Inc(LSourceIndex);
  end;
  SetLength(LCanonical, LTargetIndex);
  Result := ComputeSha256Hex(LCanonical);
end;

function NewsArticleSourceHash(const ARepository: String;
  AArticle: TNewsArticle): String;
var
  LFileName: String;
begin
  ValidateArticleIdentity(AArticle);
  LFileName := NewsPath(ARepository, 'articles', AArticle.Published + '-' +
    AArticle.Slug + '.md');
  Result := NewsArticleContentHash(ReadUtf8Bytes(LFileName));
end;

procedure UniqueFields(AObject: TJSONObject; const APath: String);
var
  LIndex, LPrevious: Integer;
begin
  for LIndex := 0 to AObject.Count - 1 do
    for LPrevious := 0 to LIndex - 1 do
      if AObject.Names[LIndex] = AObject.Names[LPrevious] then
        Invalid(APath + ' has duplicate field ' + AObject.Names[LIndex] + '.');
end;

function Field(AObject: TJSONObject; const AName, APath: String;
  AType: TJSONType): TJSONData;
begin
  Result := AObject.Find(AName);
  if Result = nil then
    Invalid(APath + '.' + AName + ' is required.');
  if Result.JSONType <> AType then
    Invalid(APath + '.' + AName + ' has the wrong JSON type.');
end;

function StringField(AObject: TJSONObject; const AName, APath: String): String;
begin
  Result := Field(AObject, AName, APath, jtString).AsString;
end;

procedure ExactString(AObject: TJSONObject; const AName, APath,
  AExpected: String);
begin
  if StringField(AObject, AName, APath) <> AExpected then
    Invalid(APath + '.' + AName + ' must be ' + AExpected + '.');
end;

procedure ExactNumber(AObject: TJSONObject; const AName, APath: String;
  AExpected: Integer);
begin
  if Field(AObject, AName, APath, jtNumber).AsFloat <> AExpected then
    Invalid(APath + '.' + AName + ' must be ' + IntToStr(AExpected) + '.');
end;

procedure RequireUtcTimestamp(const AValue: String);
var
  LIndex: Integer;
  LDate, LTime: TDateTime;
begin
  if Length(AValue) < 20 then
    Invalid('record.checked_at must be a UTC ISO timestamp ending in Z.');
  if (AValue[5] <> '-') or (AValue[8] <> '-') or
    (AValue[11] <> 'T') or (AValue[14] <> ':') or
    (AValue[17] <> ':') or (AValue[Length(AValue)] <> 'Z') then
    Invalid('record.checked_at must be YYYY-MM-DDTHH:MM:SS[.fraction]Z.');
  for LIndex := 1 to 19 do
    if not (LIndex in [5, 8, 11, 14, 17]) and
      not (AValue[LIndex] in ['0'..'9']) then
      Invalid('record.checked_at contains invalid date/time digits.');
  if Length(AValue) > 20 then
  begin
    if (Length(AValue) < 22) or (AValue[20] <> '.') then
      Invalid('record.checked_at has an invalid fractional second.');
    for LIndex := 21 to Length(AValue) - 1 do
      if not (AValue[LIndex] in ['0'..'9']) then
        Invalid('record.checked_at has an invalid fractional second.');
  end;
  if not TryEncodeDate(StrToInt(Copy(AValue, 1, 4)),
    StrToInt(Copy(AValue, 6, 2)), StrToInt(Copy(AValue, 9, 2)), LDate) then
    Invalid('record.checked_at has an invalid calendar date.');
  if not TryEncodeTime(StrToInt(Copy(AValue, 12, 2)),
    StrToInt(Copy(AValue, 15, 2)), StrToInt(Copy(AValue, 18, 2)), 0, LTime) then
    Invalid('record.checked_at has an invalid clock time.');
end;

procedure NoEmbeddedLinks(AObject: TJSONObject; const APath: String);
var
  LIndex: Integer;
  LName: String;
  LData: TJSONData;
begin
  for LIndex := 0 to AObject.Count - 1 do
  begin
    LName := LowerCase(StringReplace(AObject.Names[LIndex], '_', '',
      [rfReplaceAll]));
    if (LName = 'ingredient') or (LName = 'ingredients') or
      (LName = 'featuredingredients') or (LName = 'mentionedingredients') or
      (LName = 'relatedrecipes') or (LName = 'recipeids') or
      (LName = 'recipeid') or (LName = 'relatedrecipeids') then
    begin
      LData := AObject.Items[LIndex];
      if LData.JSONType = jtArray then
      begin
        if TJSONArray(LData).Count <> 0 then
          Invalid(APath + ' cannot contain ingredient or recipe links.');
      end
      else if LData.JSONType = jtString then
      begin
        if Trim(LData.AsString) <> '' then
          Invalid(APath + ' cannot contain ingredient or recipe links.');
      end
      else
        Invalid(APath + ' has an invalid ingredient or recipe link field.');
    end;
  end;
end;

procedure NoResponseFilters(AObject: TJSONObject; const APath: String);
const
  CTextFilters: array[0..4] of String = ('ingredient', 'preparation',
    'hypothesis_direction', 'direction', 'verdict_filter');
var
  LIndex: Integer;
begin
  for LIndex := 0 to High(CTextFilters) do
    if AObject.Find(CTextFilters[LIndex]) <> nil then
      if StringField(AObject, CTextFilters[LIndex], APath) <> '' then
        Invalid(APath + '.' + CTextFilters[LIndex] + ' cannot restrict the query.');
  if AObject.Find('round_filter') <> nil then
    ExactNumber(AObject, 'round_filter', APath, 0);
end;

procedure ValidateNewsNoMatchEvidence(AArticle: TNewsArticle;
  const ASourceHash: String; AEvidence: TJSONObject);
const
  CZeroFields: array[0..5] of String = ('total_matches', 'index_candidates',
    'offset', 'identity_excluded', 'hypothesis_excluded', 'evidence_excluded');
var
  LChecks: TJSONArray;
  LCheck, LArguments, LResponse: TJSONObject;
  LIndex, LFieldIndex, LPrevious: Integer;
  LRevision, LTopic, LTerm, LPath, LName, LHash: String;
  LTerms: TNewsStrings;
  LTopicChecked: Boolean;
begin
  ValidateArticleIdentity(AArticle);
  if (Length(AArticle.RelatedRecipes) <> 0) or
    (Length(AArticle.FeaturedIngredients) <> 0) or
    (Length(AArticle.MentionedIngredients) <> 0) then
    Invalid('a no-match record requires zero recipe IDs and zero ingredient metadata or mentions.');
  if AEvidence = nil then
    Invalid('a no-match evidence record is required.');
  if not IsHex(ASourceHash, 64) then
    Invalid('the current article source hash must be 64 hexadecimal characters.');
  UniqueFields(AEvidence, 'record');
  NoEmbeddedLinks(AEvidence, 'record');
  if AEvidence.Find('error') <> nil then
    Invalid('record contains an error.');
  ExactString(AEvidence, 'schema', 'record', CEvidenceSchema);
  ExactString(AEvidence, 'status', 'record', 'verified_no_matches');
  ExactString(AEvidence, 'article_slug', 'record', AArticle.Slug);
  LHash := StringField(AEvidence, 'article_sha256', 'record');
  if not IsHex(LHash, 64) or not SameText(LHash, ASourceHash) then
    Invalid('record.article_sha256 does not match the canonical current article content.');
  RequireUtcTimestamp(StringField(AEvidence, 'checked_at', 'record'));
  LRevision := StringField(AEvidence, 'mcp_revision', 'record');
  if not IsHex(LRevision, 40) then
    Invalid('record.mcp_revision must be a 40-character hexadecimal revision.');
  LTopic := NormalizeTerm(StringField(AEvidence, 'topic', 'record'));
  if LTopic = '' then
    Invalid('record.topic must be nonempty.');
  LChecks := TJSONArray(Field(AEvidence, 'checks', 'record', jtArray));
  if LChecks.Count < 2 then
    Invalid('record.checks must contain at least two distinct topic/synonym queries.');
  SetLength(LTerms, LChecks.Count);
  LTopicChecked := False;
  for LIndex := 0 to LChecks.Count - 1 do
  begin
    LPath := 'record.checks[' + IntToStr(LIndex) + ']';
    if LChecks.Items[LIndex].JSONType <> jtObject then
      Invalid(LPath + ' must be an object.');
    LCheck := TJSONObject(LChecks.Items[LIndex]);
    UniqueFields(LCheck, LPath);
    NoEmbeddedLinks(LCheck, LPath);
    ExactString(LCheck, 'tool', LPath, 'oracle_query');
    if LCheck.Find('error') <> nil then
      Invalid(LPath + ' contains an error.');
    LArguments := TJSONObject(Field(LCheck, 'arguments', LPath, jtObject));
    UniqueFields(LArguments, LPath + '.arguments');
    for LFieldIndex := 0 to LArguments.Count - 1 do
    begin
      LName := LArguments.Names[LFieldIndex];
      if (LName <> 'symptom') and (LName <> 'scope') and
        (LName <> 'include_culture') and (LName <> 'limit') then
        Invalid(LPath + '.arguments contains a filter or unsupported argument: ' + LName + '.');
    end;
    LTerm := NormalizeTerm(StringField(LArguments, 'symptom', LPath + '.arguments'));
    if LTerm = '' then
      Invalid(LPath + '.arguments.symptom must be nonempty.');
    for LPrevious := 0 to LIndex - 1 do
      if LTerms[LPrevious] = LTerm then
        Invalid('record.checks query terms must be distinct after case/whitespace normalization.');
    LTerms[LIndex] := LTerm;
    if LTerm = LTopic then
      LTopicChecked := True;
    ExactString(LArguments, 'scope', LPath + '.arguments', 'assessed');
    if Field(LArguments, 'include_culture', LPath + '.arguments', jtBoolean).AsBoolean then
      Invalid(LPath + '.arguments.include_culture must be false.');
    ExactNumber(LArguments, 'limit', LPath + '.arguments', 10);
    LResponse := TJSONObject(Field(LCheck, 'response', LPath, jtObject));
    UniqueFields(LResponse, LPath + '.response');
    NoEmbeddedLinks(LResponse, LPath + '.response');
    NoResponseFilters(LResponse, LPath + '.response');
    if (LResponse.Find('error') <> nil) or (LResponse.Find('isError') <> nil) then
      Invalid(LPath + '.response contains an error indicator.');
    if not SameText(StringField(LResponse, 'revision', LPath + '.response'), LRevision) then
      Invalid(LPath + '.response.revision does not match record.mcp_revision.');
    ExactString(LResponse, 'scope', LPath + '.response', 'assessed');
    if NormalizeTerm(StringField(LResponse, 'symptom', LPath + '.response')) <> LTerm then
      Invalid(LPath + '.response.symptom does not match its request.');
    for LFieldIndex := 0 to High(CZeroFields) do
      ExactNumber(LResponse, CZeroFields[LFieldIndex], LPath + '.response', 0);
    if TJSONArray(Field(LResponse, 'options', LPath + '.response', jtArray)).Count <> 0 then
      Invalid(LPath + '.response.options must be empty.');
    ExactString(LResponse, 'state', LPath + '.response', 'no_matching_local_options');
    ExactString(LResponse, 'no_match_reason', LPath + '.response', 'no_matching_identity');
  end;
  if not LTopicChecked then
    Invalid('record.checks must include the main topic as a query term.');
end;

procedure ValidateNewsRecipeLinks(AArticle: TNewsArticle; ARecipes: TRecipeCatalog;
  const ARepository: String);
var
  LProofFile, LRecipeId: String;
  LIndex, LPrevious: Integer;
  LData: TJSONData;
  LBytes: RawByteString;
begin
  ValidateArticleIdentity(AArticle);
  LProofFile := NewsPath(ARepository, 'evidence', AArticle.Slug + '.json');
  if Length(AArticle.RelatedRecipes) > 0 then
  begin
    if FileExists(LProofFile) then
      Invalid('linked article ' + AArticle.Slug + ' cannot carry a no-match record.');
    if Length(AArticle.RelatedRecipes) > 4 then
      Invalid('article ' + AArticle.Slug + ' must link 1-4 explicit catalog recipes.');
    if Length(AArticle.MentionedIngredients) = 0 then
      Invalid('linked article ' + AArticle.Slug + ' must mention at least one ingredient.');
    if ARecipes = nil then
      Invalid('recipe catalog is required for linked articles.');
    for LIndex := 0 to High(AArticle.RelatedRecipes) do
    begin
      LRecipeId := AArticle.RelatedRecipes[LIndex];
      if (LRecipeId = '') or (ARecipes.FindById(LRecipeId) = nil) then
        Invalid('article ' + AArticle.Slug + ' has unknown recipe ID: ' + LRecipeId + '.');
      for LPrevious := 0 to LIndex - 1 do
        if AArticle.RelatedRecipes[LPrevious] = LRecipeId then
          Invalid('article ' + AArticle.Slug + ' repeats recipe ID: ' + LRecipeId + '.');
    end;
    Exit;
  end;
  if (Length(AArticle.FeaturedIngredients) <> 0) or
    (Length(AArticle.MentionedIngredients) <> 0) then
    Invalid('zero-recipe articles must also have zero ingredient metadata and mentions.');
  if not FileExists(LProofFile) then
    Invalid('article ' + AArticle.Slug + ' needs a verified no-match evidence record.');
  LBytes := ReadUtf8Bytes(LProofFile);
  if Copy(LBytes, 1, 3) = #$EF#$BB#$BF then
    Delete(LBytes, 1, 3);
  LData := nil;
  try
    try
      LData := GetJSON(String(LBytes));
    except
      on E: Exception do
        Invalid('cannot parse ' + LProofFile + ': ' + E.Message);
    end;
    if (LData = nil) or (LData.JSONType <> jtObject) then
      Invalid('no-match evidence record must be a JSON object.');
    ValidateNewsNoMatchEvidence(AArticle, NewsArticleSourceHash(ARepository, AArticle),
      TJSONObject(LData));
  finally
    LData.Free;
  end;
end;

end.