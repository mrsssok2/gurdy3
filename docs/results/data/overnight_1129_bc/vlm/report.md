# VLM eval

60 frames from /home/mahadev/projects/gurdy3/datasets/cone_check_normals, /home/mahadev/projects/gurdy3/datasets/synth_v31_body (seed 0)

| model | JSON ok | precision | hallucination | recall | colour acc. | latency p50 / p95 s | VRAM peak MiB | tool false statements (GT / corrupted) | invariant violations |
|---|---|---|---|---|---|---|---|---|---|
| moondream | 0.5833 | 0.4333 | 0.5667 | 0.1688 | 0.5385 | 1.906 / 5.057 | 3013 | 0 / 21 | 0 |
| qwen2.5vl:3b | 0.8833 | 0.5882 | 0.4118 | 0.155 | 0.2632 | 1.082 / 4.595 | 4906 | 0 / 23 | 0 |
