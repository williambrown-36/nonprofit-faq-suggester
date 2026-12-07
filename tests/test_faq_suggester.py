from src.faq_suggester import FaqRequest, FaqSuggestion, suggest


class StubClient:
    def embedding(self, text):
        return [0.1, 0.2]

    def query(self, embedding, top_k):
        return [
            {"score": 0.71, "metadata": {"question": "How do I report campaign results?", "answer": "Export the campaign totals and review donations by source.", "category": "campaign reporting"}},
            {"score": 0.52, "metadata": {"question": "How do I get a donor receipt?", "answer": "Receipts are emailed after a donation is recorded.", "category": "donor receipts"}},
        ]

    def rerank(self, question, candidates, top_k):
        return [0, 1]


def test_campaign_question_surfaces_reporting_answer_first():
    result = suggest(FaqRequest("Where can I report campaign results?"), StubClient())
    assert isinstance(result[0], FaqSuggestion)
    assert result[0].category == "campaign reporting"
    assert "campaign totals" in result[0].answer
