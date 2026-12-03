program ScalingProbe;
{$mode delphi}{$H+}
uses SysUtils, parkinsonsoracle.recipes;
var
  Checks: Integer = 0;
  Digest: Int64 = 0;

procedure Check(ACondition: Boolean; const AName: String);
begin
  if not ACondition then raise Exception.Create('FAIL: ' + AName);
  Inc(Checks);
end;

procedure Expect(const AName: String; AValue: Double; const AExpected: String);
var S: String;
begin
  S := FormatRecipeAmount(AValue);
  Check(S = AExpected, AName + ': ' + S + ' expected ' + AExpected);
  WriteLn(AName, '=', S);
end;

function DisplayValue(const AText: String): Double;
var P: Integer; S: String; Whole: Double;
begin
  S := AText;
  Whole := 0;
  P := Pos(' ', S);
  if P > 0 then
  begin
    Whole := StrToFloat(Copy(S, 1, P - 1));
    Delete(S, 1, P);
  end;
  P := Pos('/', S);
  if P > 0 then
    Result := Whole + StrToFloat(Copy(S, 1, P - 1)) /
      StrToFloat(Copy(S, P + 1, Length(S)))
  else Result := Whole + StrToFloat(S);
end;

procedure HashText(const S: String);
var J: Integer;
begin
  for J := 1 to Length(S) do
    Digest := (Digest * 31 + Ord(S[J])) mod 1000000007;
end;

procedure Run;
var I, J: Integer; X, Previous, Current: Double; S: String;
    Detail: TRecipeIngredientDetail;
begin
  Check(FormatRecipeAmount(0) = '', 'zero has no quantity');
  Check(FormatRecipeAmount(-1) = '', 'negative has no quantity');
  Expect('half-minimum-rounded', 0.06 * 0.5, '1/32');
  Expect('half-minimum-exact', 0.0625 * 0.5, '1/32');
  Expect('minimum-exact', 0.0625, '1/16');
  Expect('half-eighth', 0.125 * 0.5, '1/16');
  Expect('three-minimum', 0.0625 * 3, '3/16');
  Expect('half-one-and-quarter', 1.25 * 0.5, '5/8');
  Expect('mixed-five-eighth', 2 + 0.625, '2 5/8');
  Expect('half-seven-eighth', 0.875 * 0.5, '7/16');
  Expect('third', 1 / 3, '1/3');
  Expect('half-third', 1 / 6, '1/6');
  Expect('decimal-six-tenths', 0.6, '0.6');
  Expect('whole-one', 1, '1');
  Expect('whole-two', 2, '2');
  Expect('near-one-below', 0.99, '1');
  Expect('near-one-above', 1.01, '1');
  Expect('mixed-small', 1.03125, '1 1/32');
  Expect('decimal-half-below-one', 0.95, '1');
  Expect('decimal-half-below-two', 1.95, '2');
  Expect('decimal-half-above-two', 2.55, '2.6');
  Expect('below-decimal-half', 2.55 - 0.00000001, '2.5');
  Expect('above-decimal-half', 2.55 + 0.00000001, '2.6');
  Expect('below-equal-error-sixteenth', 0.08125 - 0.00000001, '1/16');
  Expect('equal-error-sixteenth', 0.08125, '1/16');
  Expect('above-equal-error-sixteenth', 0.08125 + 0.00000001, '0.1');
  Expect('below-equal-error-three-sixteenths', 0.19375 - 0.00000001, '3/16');
  Expect('equal-error-three-sixteenths', 0.19375, '3/16');
  Expect('above-equal-error-three-sixteenths', 0.19375 + 0.00000001, '0.2');
  Expect('below-equal-error-seven-sixteenths', 0.41875 - 0.00000001, '0.4');
  Expect('equal-error-seven-sixteenths', 0.41875, '7/16');
  Expect('above-equal-error-seven-sixteenths', 0.41875 + 0.00000001, '7/16');
  Expect('equal-error-four', 4.6125, '4 5/8');
  Expect('equal-error-five', 5.6125, '5 5/8');
  Expect('equal-error-six', 6.6125, '6 5/8');
  Expect('equal-error-seven', 7.6125, '7 5/8');
  Expect('below-equal-error', 4.6125 - 0.00000001, '4.6');
  Expect('above-equal-error', 4.6125 + 0.00000001, '4 5/8');

  Detail := Default(TRecipeIngredientDetail);
  Detail.Amount := 0.0625;
  Detail.UnitName := 'tsp';
  Detail.Item := 'black pepper';
  Check(FormatIngredientLine(Detail, 0.5) = '1/32 tsp black pepper', 'scaled ingredient line');
  WriteLn('ingredient-line=', FormatIngredientLine(Detail, 0.5));
  Detail.Amount := 1.03125;
  Detail.UnitName := 'cups';
  Check(FormatIngredientMeasure(Detail) = '1 1/32 cups', 'plural for mixed amount');
  Detail.Amount := 1.01;
  Check(FormatIngredientMeasure(Detail) = '1 cup', 'singular for displayed one');
  Check(FormatScaledServings(2, 0.5) = '1 serving', 'half serving label');
  Check(FormatScaledServings(1, 1.03125) = '1 1/32 servings', 'mixed serving label');

  for I := 0 to 29 do
  begin
    X := (I + 0.5) / 10;
    for J := -1 to 1 do
    begin
      S := FormatRecipeAmount(X + J * 0.00000001);
      WriteLn('tie-', I, '-', J, '=', S);
    end;
  end;

  Previous := 0;
  for I := 60 to 100000 do
  begin
    X := I / 2000;
    S := FormatRecipeAmount(X);
    Current := DisplayValue(S);
    Check(Current + 0.0000000001 >= Previous, 'monotonic at sample ' + IntToStr(I));
    Check(Current > 0, 'positive catalog-range display');
    HashText(S);
    HashText('|');
    if ParamCount > 0 then WriteLn('sample-', I, '=', S);
    Previous := Current;
  end;
  WriteLn('sample-digest=', Digest);
  WriteLn('checks=', Checks);
end;

begin
  Run;
end.
