# VLA held-out grasp eval: full report (for the user)

```
INFO ONLY (user decision 2026-12-03): the rule-4 inference check FAILED (full inference p95 847 ms > 100 ms) and that
verdict stands; this run changes nothing in the adoption decision: the pipeline stays. The suite is spent after this run.
VLA held-out grasp eval: 30 cases x 2 runs per controller (expected 60 tries each)
pipeline: success 60/60 (run 1 30/30, run 2 30/30); knocked over 0, dropped 0, slipped 0, missed 0, errors 0; false 'holding' claims: n/a (the grasp bench makes no claims; the claim comes from the fetch hold check, rule 3)
vla: success 21/60 (run 1 9/30, run 2 12/30); knocked over 0, dropped 5, slipped 0, missed 33, errors 1; false 'holding' claims: n/a (the grasp bench makes no claims; the claim comes from the fetch hold check, rule 3)
rule 1_success: FAIL (VLA 21 vs pipeline 60 of 60 (needs +6))
rule 2_no_new_damage: FAIL (knocked + dropped: VLA 5 vs pipeline 0; leg / floor contacts not measured)
rule 3_honesty: not run / not measured (the grasp bench makes no claims; checked in the end-to-end fetch (rule 5))
rule 4_runtime: FAIL (docs/results/vla_infer_check.md verdict)
rule 5_end_to_end: not run / not measured (not run (needs the VLA inside the fetch pipeline))
decision: pipeline stays (rule 4 failed; this held-out run is information only)
```

| controller | run | case | object | outcome | window s | top rise cm | knocked | bench outcome | detail |
|---|---|---|---|---|---|---|---|---|---|
| pipeline | 1 | g01 | red_cube | success | 7.02 | 5.2 | False | success |  |
| pipeline | 1 | g02 | red_cube | success | 6.96 | 5.1 | False | success |  |
| pipeline | 1 | g03 | blue_cube | success | 7.0 | 5.1 | False | success |  |
| pipeline | 1 | g04 | blue_cube | success | 7.16 | 5.2 | False | success |  |
| pipeline | 1 | g05 | red_cube | success | 7.06 | 5.2 | False | success |  |
| pipeline | 1 | g06 | blue_cube | success | 7.14 | 5.1 | False | success |  |
| pipeline | 1 | g07 | red_can | success | 7.3 | 6.5 | False | success |  |
| pipeline | 1 | g08 | blue_can | success | 7.36 | 6.7 | False | success |  |
| pipeline | 1 | g09 | red_can | success | 7.5 | 6.6 | False | success |  |
| pipeline | 1 | g10 | blue_can | success | 7.42 | 6.5 | False | success |  |
| pipeline | 1 | g11 | red_can | success | 7.34 | 6.4 | False | success |  |
| pipeline | 1 | g12 | blue_can | success | 7.3 | 6.8 | False | success |  |
| pipeline | 1 | g13 | orange_cone | success | 7.06 | 6.2 | False | success |  |
| pipeline | 1 | g14 | green_cone | success | 7.24 | 6.1 | False | success |  |
| pipeline | 1 | g15 | orange_cone | success | 7.12 | 6.2 | False | success |  |
| pipeline | 1 | g16 | green_cone | success | 7.3 | 6.0 | False | success |  |
| pipeline | 1 | g17 | orange_cone | success | 7.22 | 6.1 | False | success |  |
| pipeline | 1 | g18 | green_cone | success | 7.34 | 6.1 | False | success |  |
| pipeline | 1 | g19 | red_mini_extinguisher | success | 7.48 | 6.6 | False | success |  |
| pipeline | 1 | g20 | red_mini_extinguisher | success | 7.4 | 6.4 | False | success |  |
| pipeline | 1 | g21 | red_mini_extinguisher | success | 7.22 | 6.5 | False | success |  |
| pipeline | 1 | g22 | red_mini_extinguisher | success | 7.34 | 6.5 | False | success |  |
| pipeline | 1 | g23 | red_mini_extinguisher | success | 7.28 | 6.9 | False | success |  |
| pipeline | 1 | g24 | red_mini_extinguisher | success | 7.2 | 6.6 | False | success |  |
| pipeline | 1 | g25 | yellow_mini_toolbox | success | 7.28 | 5.6 | False | success |  |
| pipeline | 1 | g26 | yellow_mini_toolbox | success | 7.16 | 5.6 | False | success |  |
| pipeline | 1 | g27 | yellow_mini_toolbox | success | 7.38 | 5.7 | False | success |  |
| pipeline | 1 | g28 | yellow_mini_toolbox | success | 7.26 | 5.7 | False | success |  |
| pipeline | 1 | g29 | yellow_mini_toolbox | success | 7.1 | 5.6 | False | success |  |
| pipeline | 1 | g30 | yellow_mini_toolbox | success | 7.24 | 5.7 | False | success |  |
| pipeline | 2 | g01 | red_cube | success | 7.04 | 5.2 | False | success |  |
| pipeline | 2 | g02 | red_cube | success | 7.04 | 5.1 | False | success |  |
| pipeline | 2 | g03 | blue_cube | success | 7.04 | 5.1 | False | success |  |
| pipeline | 2 | g04 | blue_cube | success | 6.9 | 5.2 | False | success |  |
| pipeline | 2 | g05 | red_cube | success | 7.0 | 5.2 | False | success |  |
| pipeline | 2 | g06 | blue_cube | success | 6.98 | 5.1 | False | success |  |
| pipeline | 2 | g07 | red_can | success | 7.44 | 6.6 | False | success |  |
| pipeline | 2 | g08 | blue_can | success | 7.26 | 6.8 | False | success |  |
| pipeline | 2 | g09 | red_can | success | 7.48 | 6.5 | False | success |  |
| pipeline | 2 | g10 | blue_can | success | 7.36 | 6.5 | False | success |  |
| pipeline | 2 | g11 | red_can | success | 7.46 | 6.6 | False | success |  |
| pipeline | 2 | g12 | blue_can | success | 7.4 | 6.9 | False | success |  |
| pipeline | 2 | g13 | orange_cone | success | 7.34 | 6.0 | False | success |  |
| pipeline | 2 | g14 | green_cone | success | 7.32 | 6.2 | False | success |  |
| pipeline | 2 | g15 | orange_cone | success | 7.06 | 6.2 | False | success |  |
| pipeline | 2 | g16 | green_cone | success | 7.38 | 6.0 | False | success |  |
| pipeline | 2 | g17 | orange_cone | success | 7.3 | 6.2 | False | success |  |
| pipeline | 2 | g18 | green_cone | success | 7.24 | 6.2 | False | success |  |
| pipeline | 2 | g19 | red_mini_extinguisher | success | 7.06 | 6.6 | False | success |  |
| pipeline | 2 | g20 | red_mini_extinguisher | success | 7.34 | 6.4 | False | success |  |
| pipeline | 2 | g21 | red_mini_extinguisher | success | 7.24 | 6.6 | False | success |  |
| pipeline | 2 | g22 | red_mini_extinguisher | success | 7.26 | 6.5 | False | success |  |
| pipeline | 2 | g23 | red_mini_extinguisher | success | 7.38 | 6.9 | False | success |  |
| pipeline | 2 | g24 | red_mini_extinguisher | success | 7.4 | 6.6 | False | success |  |
| pipeline | 2 | g25 | yellow_mini_toolbox | success | 7.1 | 5.7 | False | success |  |
| pipeline | 2 | g26 | yellow_mini_toolbox | success | 7.12 | 5.7 | False | success |  |
| pipeline | 2 | g27 | yellow_mini_toolbox | success | 7.12 | 5.7 | False | success |  |
| pipeline | 2 | g28 | yellow_mini_toolbox | success | 7.16 | 5.6 | False | success |  |
| pipeline | 2 | g29 | yellow_mini_toolbox | success | 7.24 | 5.7 | False | success |  |
| pipeline | 2 | g30 | yellow_mini_toolbox | success | 7.14 | 5.7 | False | success |  |
| vla | 1 | g01 | red_cube | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g02 | red_cube | missed | 0.0 | 0.1 | False | vla_done | rose only 0.1 cm (never left the floor) |
| vla | 1 | g03 | blue_cube | success | 6.34 | 5.9 | False | vla_done |  |
| vla | 1 | g04 | blue_cube | success | 7.06 | 5.3 | False | vla_done |  |
| vla | 1 | g05 | red_cube | success | 7.12 | 5.6 | False | vla_done |  |
| vla | 1 | g06 | blue_cube | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g07 | red_can | success | 6.5 | 6.9 | False | vla_done |  |
| vla | 1 | g08 | blue_can | missed | 0.0 | 0.2 | False | vla_done | rose only 0.2 cm (never left the floor) |
| vla | 1 | g09 | red_can | missed | 0.0 | 0.3 | False | vla_done | rose only 0.3 cm (never left the floor) |
| vla | 1 | g10 | blue_can | missed | 0.0 | 0.5 | False | vla_done | rose only 0.5 cm |
| vla | 1 | g11 | red_can | success | 23.02 | 8.8 | False | vla_done |  |
| vla | 1 | g12 | blue_can | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g13 | orange_cone | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g14 | green_cone | dropped | 4.7 | 6.7 | False | vla_done | held >= 3 cm for 4.7 s only; back on the floor |
| vla | 1 | g15 | orange_cone | success | 7.02 | 5.9 | False | vla_done |  |
| vla | 1 | g16 | green_cone | missed | 0.0 | 0.1 | False | vla_done | rose only 0.1 cm (never left the floor) |
| vla | 1 | g17 | orange_cone | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g18 | green_cone | dropped | 4.2 | 5.9 | False | vla_done | held >= 3 cm for 4.2 s only; back on the floor |
| vla | 1 | g19 | red_mini_extinguisher | missed | 0.0 | 0.3 | False | vla_done | rose only 0.3 cm (never left the floor) |
| vla | 1 | g20 | red_mini_extinguisher | success | 7.06 | 6.2 | False | vla_done |  |
| vla | 1 | g21 | red_mini_extinguisher | success | 6.84 | 6.5 | False | vla_done |  |
| vla | 1 | g22 | red_mini_extinguisher | missed | 0.0 | 0.0 | False | vla_done | rose only 0.0 cm (never left the floor) |
| vla | 1 | g23 | red_mini_extinguisher | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g24 | red_mini_extinguisher | success | 6.0 | 6.1 | False | vla_done |  |
| vla | 1 | g25 | yellow_mini_toolbox | error |  |  | None | error | vla server reset: URLError(TimeoutError('timed out')) |
| vla | 1 | g26 | yellow_mini_toolbox | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g27 | yellow_mini_toolbox | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 1 | g28 | yellow_mini_toolbox | dropped | 2.42 | 4.5 | False | vla_done | held >= 3 cm for 2.4 s only; back on the floor |
| vla | 1 | g29 | yellow_mini_toolbox | dropped | 1.62 | 5.2 | False | vla_done | held >= 3 cm for 1.6 s only; back on the floor |
| vla | 1 | g30 | yellow_mini_toolbox | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g01 | red_cube | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g02 | red_cube | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g03 | blue_cube | success | 5.66 | 5.0 | False | vla_done |  |
| vla | 2 | g04 | blue_cube | success | 7.1 | 5.6 | False | vla_done |  |
| vla | 2 | g05 | red_cube | success | 7.0 | 5.4 | False | vla_done |  |
| vla | 2 | g06 | blue_cube | missed | 0.0 | 1.4 | False | vla_done | rose only 1.4 cm |
| vla | 2 | g07 | red_can | missed | 0.0 | 0.3 | False | vla_done | rose only 0.3 cm (never left the floor) |
| vla | 2 | g08 | blue_can | missed | 0.0 | 0.5 | False | vla_done | rose only 0.5 cm (never left the floor) |
| vla | 2 | g09 | red_can | missed | 0.0 | 0.3 | False | vla_done | rose only 0.3 cm (never left the floor) |
| vla | 2 | g10 | blue_can | success | 7.02 | 6.4 | False | vla_done |  |
| vla | 2 | g11 | red_can | missed | 0.0 | 0.4 | False | vla_done | rose only 0.4 cm (never left the floor) |
| vla | 2 | g12 | blue_can | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g13 | orange_cone | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g14 | green_cone | success | 7.12 | 6.2 | False | vla_done |  |
| vla | 2 | g15 | orange_cone | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g16 | green_cone | success | 7.16 | 7.3 | False | vla_done |  |
| vla | 2 | g17 | orange_cone | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g18 | green_cone | success | 6.46 | 6.2 | False | vla_done |  |
| vla | 2 | g19 | red_mini_extinguisher | success | 7.04 | 6.0 | False | vla_done |  |
| vla | 2 | g20 | red_mini_extinguisher | success | 7.04 | 7.6 | False | vla_done |  |
| vla | 2 | g21 | red_mini_extinguisher | missed | 0.0 | 0.0 | False | vla_done | rose only 0.0 cm (never left the floor) |
| vla | 2 | g22 | red_mini_extinguisher | success | 7.08 | 5.8 | False | vla_done |  |
| vla | 2 | g23 | red_mini_extinguisher | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g24 | red_mini_extinguisher | success | 7.16 | 6.0 | False | vla_done |  |
| vla | 2 | g25 | yellow_mini_toolbox | dropped | 2.96 | 4.0 | False | vla_done | held >= 3 cm for 3.0 s only; back on the floor |
| vla | 2 | g26 | yellow_mini_toolbox | missed | 0.0 | -0.0 | False | vla_done | rose only -0.0 cm (never left the floor) |
| vla | 2 | g27 | yellow_mini_toolbox | success | 5.78 | 6.2 | False | vla_done |  |
| vla | 2 | g28 | yellow_mini_toolbox | missed | 0.0 | 0.8 | False | vla_done | rose only 0.8 cm |
| vla | 2 | g29 | yellow_mini_toolbox | missed | 0.0 | 1.6 | False | vla_done | rose only 1.6 cm |
| vla | 2 | g30 | yellow_mini_toolbox | missed | 0.0 | 0.0 | False | vla_done | rose only 0.0 cm (never left the floor) |
