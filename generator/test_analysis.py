from django.test import SimpleTestCase, TestCase

from .analysis import analyze_outputs, cosine_similarity, jaccard_similarity, text_stats, tokenize
from .models import GenerationRequest, ModelGeneration
from .providers import CloudflareProvider, DeepSeekProvider, ProviderRequestRejected, ReplicateProvider
from .services import serialize_generation


class AnalysisTests(SimpleTestCase):
    def test_tokenize_lowercases_and_ignores_punctuation(self):
        self.assertEqual(tokenize("Hello, HELLO world! It's 2026."), ["hello", "hello", "world", "it's", "2026"])

    def test_tokenize_rejects_non_strings(self):
        for value in (None, 42, ["text"], {"text": "x"}):
            self.assertEqual(tokenize(value), [])

    def test_text_stats_empty_input_is_zeroed_not_an_error(self):
        stats = text_stats("")
        self.assertEqual(stats["words"], 0)
        self.assertIsNone(stats["flesch_reading_ease"])
        self.assertEqual(text_stats(None)["characters"], 0)

    def test_text_stats_counts_and_diversity(self):
        stats = text_stats("The cat sat. The cat slept well today.")
        self.assertEqual(stats["words"], 8)
        self.assertEqual(stats["sentences"], 2)
        self.assertEqual(stats["unique_words"], 6)
        self.assertAlmostEqual(stats["lexical_diversity"], 0.75)

    def test_identical_texts_have_perfect_similarity(self):
        tokens = tokenize("alpha beta beta gamma")
        self.assertEqual(cosine_similarity(tokens, tokens), 1.0)
        self.assertEqual(jaccard_similarity(tokens, tokens), 1.0)

    def test_disjoint_and_empty_texts_have_zero_similarity(self):
        self.assertEqual(cosine_similarity(["a"], ["b"]), 0.0)
        self.assertEqual(cosine_similarity([], ["b"]), 0.0)
        self.assertEqual(jaccard_similarity([], []), 0.0)

    def test_analyze_outputs_ranks_consensus_and_divergence(self):
        result = analyze_outputs([
            {"key": "a", "name": "A", "text": "the tide rises over the harbor wall"},
            {"key": "b", "name": "B", "text": "the tide rises over the harbor wall today"},
            {"key": "c", "name": "C", "text": "quantum circuits entangle distant qubits"},
        ])
        self.assertEqual(result["most_divergent"], "c")
        self.assertIn(result["most_consensus"], {"a", "b"})
        self.assertEqual(len(result["pairs"]), 3)
        self.assertGreater(result["mean_pairwise_cosine"], 0)
        self.assertEqual(result["word_count_range"], [5, 8])

    def test_analyze_outputs_needs_two_usable_texts(self):
        self.assertIsNone(analyze_outputs([]))
        self.assertIsNone(analyze_outputs([{"key": "a", "text": "only one"}]))
        self.assertIsNone(analyze_outputs([
            {"key": "a", "text": ""}, {"key": "b", "text": None}, "junk", None,
        ]))

    def test_analyze_outputs_caps_oversized_text(self):
        huge = "word " * 60_000
        result = analyze_outputs([
            {"key": "a", "text": huge}, {"key": "b", "text": huge},
        ])
        self.assertLessEqual(result["models"][0]["words"], 20_000)


class UnknownModelHardeningTests(SimpleTestCase):
    """An unknown catalog key must be a displayable error, not a KeyError 500."""

    def test_replicate_unknown_model(self):
        with self.assertRaises(ProviderRequestRejected):
            ReplicateProvider(token="x").create_prediction("no-such-model", "hi")

    def test_deepseek_unknown_model(self):
        with self.assertRaises(ProviderRequestRejected):
            DeepSeekProvider(token="x").create_prediction("no-such-model", "hi")

    def test_cloudflare_unknown_model(self):
        token = "a" * 32 + ":token"
        with self.assertRaises(ProviderRequestRejected):
            CloudflareProvider(token).create_prediction("no-such-model", "hi")


class SerializeAnalysisTests(TestCase):
    def test_text_run_includes_analysis_block(self):
        record = GenerationRequest.objects.create(prompt="describe", kind="text", status="succeeded")
        ModelGeneration.objects.create(
            request=record, model_key="a", model_name="A", status="succeeded",
            output_text="the harbor tide rises at dawn",
        )
        ModelGeneration.objects.create(
            request=record, model_key="b", model_name="B", status="succeeded",
            output_text="the harbor tide rises at dusk",
        )
        ModelGeneration.objects.create(
            request=record, model_key="c", model_name="C", status="failed", error="boom",
        )
        data = serialize_generation(record)
        self.assertIsNotNone(data["analysis"])
        self.assertEqual({m["key"] for m in data["analysis"]["models"]}, {"a", "b"})

    def test_image_run_omits_analysis(self):
        record = GenerationRequest.objects.create(prompt="draw", kind="image", status="succeeded")
        ModelGeneration.objects.create(
            request=record, model_key="a", model_name="A", status="succeeded",
            output_urls=["https://example.com/a.png"],
        )
        self.assertIsNone(serialize_generation(record)["analysis"])
