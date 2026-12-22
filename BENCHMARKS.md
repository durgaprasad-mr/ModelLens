# ModelLens benchmarks

Local work only — no provider calls. Live comparison latency is dominated
by the provider (Replicate / DeepSeek / Cloudflare), your network, and
queue polling, none of which these numbers measure.

Reproduce:

```bash
python benchmarks/bench_analysis.py          # table
python benchmarks/bench_analysis.py --json   # machine-readable
```

Method: median of 7 repeats, each repeat averaging the stated iterations,
on the machine below. Re-run on your hardware before quoting numbers.

Measured 2026-12-22, Python 3.12.3, Linux x86_64 (shared cloud VM):

| Benchmark | Median | Min |
| --- | ---: | ---: |
| `analyze_outputs`: 4 answers, ~500 words each (6 pairwise similarities) | 3.76 ms/op | 3.66 ms/op |
| `text_stats`: one ~500-word answer | 0.66 ms/op | 0.65 ms/op |
| `tokenize`: one ~500-word answer | 0.11 ms/op | 0.10 ms/op |
| Catalog mode filter over all 106 catalog models | 0.012 ms/op | 0.012 ms/op |

Takeaway: the lexical analysis added to text/vision comparisons costs a
few milliseconds per status response — negligible next to a provider
request, which is why it runs inline instead of in a background worker.
