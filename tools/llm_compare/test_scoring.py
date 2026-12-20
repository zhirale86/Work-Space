from compare import parse_json, score_extract

TRUTH = {"instrument": "BRH7", "timeframe": "H1", "last_price": 91.82, "levels": [93.02, 97.31, 88.70]}


def test_perfect_answer_gets_100():
    answer = '```json\n{"instrument": "BRH7", "timeframe": "H1", "last_price": 91.82, "levels": [93.02, 97.31, 88.7]}\n```'
    assert score_extract(answer, TRUTH).points == 100


def test_not_json_gets_zero():
    assert score_extract("Цена около 92, тренд вниз", TRUTH).points == 0


def test_invented_levels_are_penalised():
    answer = '{"instrument": "BRH7", "timeframe": "H1", "last_price": 91.82, "levels": [93.02, 97.31, 88.7, 105, 110]}'
    s = score_extract(answer, TRUTH)
    assert s.invented_levels == 2
    assert s.points == 90


def test_price_with_comma_and_partial_levels():
    answer = '{"instrument": "brh7", "timeframe": "D1", "last_price": "91,90", "levels": [93.05]}'
    s = score_extract(answer, TRUTH)
    assert s.instrument_ok and not s.timeframe_ok
    assert round(s.price_error_pct, 3) == 0.087
    assert s.levels_found == 1


def test_parse_json_rejects_garbage():
    assert parse_json("{не json}") is None
