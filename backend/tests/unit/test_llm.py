from types import SimpleNamespace

from app.llm import GroqFactExtractor, ResilientFactExtractor


class FakeGroq:
    def __init__(self, payload):
        self.payload = payload
        self.chat = SimpleNamespace(completions=self)

    def create(self, **_kwargs):
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.payload))],
            usage=SimpleNamespace(prompt_tokens=100, completion_tokens=25),
        )


def test_groq_extraction_accepts_only_exact_evidence():
    extractor = GroqFactExtractor(
        FakeGroq('{"facts":[{"key":"termination_notice","evidence":"30 days written notice"},{"key":"invented","evidence":"not in source"}]}')
    )
    result = extractor.extract("Either party may terminate with 30 days written notice.")

    assert [(fact.key, fact.value) for fact in result.facts] == [("termination_notice", "30 days written notice")]
    assert result.rejected_candidates == 1
    assert result.input_tokens == 100
    assert result.output_tokens == 25
    assert result.cost_usd > 0


def test_resilient_extractor_keeps_offline_facts_when_provider_fails():
    class BrokenProvider:
        def extract(self, _content):
            raise RuntimeError("provider unavailable")

    result = ResilientFactExtractor(BrokenProvider()).extract("Monthly fee: USD 5,000")

    assert result.provider == "offline_fallback"
    assert [(fact.key, fact.value) for fact in result.facts] == [("monthly_fee", "USD 5,000")]
