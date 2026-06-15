# Domain Context

- **Smartphone:** A fixed catalog alternative with typed values for eight criteria. Active phones appear in new analyses; explicit soft retirement preserves historical evidence.
- **Criterion:** One canonical decision dimension with an ID, label, unit, direction, and smartphone field.
- **Preference Model:** Either direct non-negative weights or a reciprocal pairwise AHP matrix.
- **Ranking:** A deterministic TOPSIS ordering and its calculation evidence.
- **Saved Analysis:** A durable ranking record addressed by a UUID and restorable from a route.
- **Detection:** A vision result that may contain no match; confidence is never implied when below threshold.
- **Model Artifact:** An optional local ONNX file registered under an explicit model key.
- **Explanation:** An answer grounded in catalog and saved-ranking evidence, with fallback metadata.
- **Catalog Provenance:** The source and as-of information describing seeded, non-live catalog values.

Direct slider values are normalized directly. They are not AHP. Pairwise AHP is a separate preference mode and reports its consistency ratio.
