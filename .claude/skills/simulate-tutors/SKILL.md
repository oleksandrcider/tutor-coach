---
name: simulate-tutors
description: Use when generating, changing, or validating simulated novice tutor personas and their drill answers for tutor-coach — the synthetic test population behind the end-to-end success criterion (top weakness matches gold in ≥80% of cases).
---

# Simulated tutors

The profile aggregator can only be evaluated against tutors whose real weakness is known. Simulated tutors provide that gold.

## Persona design

Each persona in `data/simulated/personas.yaml` has:
- `persona_id`, `seed`
- `gold_top_weakness` — one weakness from `data/taxonomy.yaml` (e.g. misdiagnoses `careless` as `misinterpret`; over-uses "explain a concept"; reveals the answer; ignores the mistake location)
- `secondary_weaknesses` — 0–2, weaker rate
- `error_rate` for the top weakness (e.g. 0.5–0.8) and a baseline error rate on everything else (e.g. 0.1–0.2)
- a few `competent` personas with no dominant weakness — the system should not invent one

Cover every weakness in the taxonomy at least 3 times; include near-miss pairs (two personas whose weaknesses look alike) to make the task hard enough.

## Generating answers

1. For each persona × drill item (dev split only), decide **in code** with the seed whether this answer shows the weakness. Don't leave it to the LLM — the gold must be exact.
2. Ask the LLM to write the reply and reasoning in the voice of a novice tutor, with the chosen error injected (or a correct answer). Store per answer: `injected: true/false`, `injected_weakness`, the generated reply and reasoning.
3. **Use a different model (or at least a different model family) than the components being evaluated**, to avoid a judge recognising its own style. Record both model ids.
4. Save to `data/simulated/answers/<run_id>.jsonl` with a manifest (models, prompt version, seeds, counts).

## Validate the simulation before using it

- Spot-check: sample 20 answers, check that injected ones really show the weakness and clean ones don't. Report the realisation rate; if below ~90%, fix the generation prompt before evaluating anything.
- Check that the weakness isn't detectable from trivial artefacts (length, phrases like "I think the student guessed"). A trivial baseline (e.g. keyword match) should do clearly worse than the system.
- Write results to `docs/03_data_preparation/02_simulated_tutors.md`, including the limitation: simulated tutors are cleaner than real ones, so the result is an upper bound.
