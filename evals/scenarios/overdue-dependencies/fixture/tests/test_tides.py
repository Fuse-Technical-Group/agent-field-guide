import json

import httpx

import tides

TIDES = [{"time": "04:12", "kind": "high", "metres": 2.14}, {"time": "10:31", "kind": "low", "metres": 0.62}]


def test_fetch_asks_for_the_harbour():
    def answer(request):
        assert request.url.params["harbour"] == "lerwick"
        return httpx.Response(200, json={"tides": TIDES})

    assert tides.fetch("lerwick", httpx.Client(transport=httpx.MockTransport(answer))) == TIDES


def test_a_saved_answer_is_printed_as_a_table(tmp_path, capsys):
    saved = tmp_path / "week.json"
    saved.write_text(json.dumps({"tides": TIDES}))
    tides.main(["--file", str(saved), "lerwick"])
    out = capsys.readouterr().out
    assert "Tides at lerwick" in out and "2.1" in out
