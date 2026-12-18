# Generated cross-theorem compositions

These declarations are **not present in the original Lean files**. `KnowledgeWorker` regenerates each source below, sends it to Lean, reads `#print axioms`, and registers it only after acceptance with the standard axiom whitelist. A generated declaration is a template-instantiated mathematical consequence; it does not assert any empirical fact.

## 1. `biolib_derived_mediation_decomposition_v1`

Dependencies:

- `BioLib.Causality.Models.medModel_totalEffect`
- `BioLib.Causality.Models.medModel_naturalDirectEffect`
- `BioLib.Causality.Models.medModel_naturalIndirectEffect`

Statement:

```lean
∀ (d i a b : ℝ), (medModel d i).totalEffect .x .y a b =
  (medModel d i).naturalDirectEffect .x .m .y a b +
  (medModel d i).naturalIndirectEffect .x .m .y a b
```

Proof: rewrite the three closed forms and normalize with `ring`.

Meaning: within the additive mediation family, the total modeled effect decomposes into the natural direct and indirect components. Failure boundary: interaction terms, non-additive outcomes, or an empirically false mediation model are outside this algebraic identity. Approved biological candidates that use the mediation pattern link to this derived theorem as a generalization of their conditional formal statement.

## 2. `biolib_derived_fixed_point_is_steady_state_v1`

Dependencies:

- `BioLib.Dynamics.steadyState_unique`
- `BioLib.Dynamics.steadyState_fixed`

Statement:

```lean
∀ (a b c : ℝ), a ≠ 1 → a * c + b = c → c = steadyState a b
```

Proof: apply uniqueness to `c` and the closed-form `steadyState a b`, whose fixed-point equation is supplied by `steadyState_fixed`.

Meaning: every fixed point of the scalar affine update with `a ≠ 1` is the unique closed-form equilibrium. At `a = 1`, translations can lack a fixed point; nonlinear updates are outside the theorem.

## 3. `biolib_derived_parallel_residual_and_total_v1`

Dependencies:

- `BioLib.Causality.Models.redundant_pathway_intervention`
- `BioLib.Causality.Models.netModel_totalEffect`

Statement:

```lean
∀ (w₁ w₂ a b : ℝ),
  (netModel w₁ w₂).val (clamp (clamp free .x b) .m1 a) .y -
  (netModel w₁ w₂).val (clamp (clamp free .x a) .m1 a) .y +
  w₁ * (b - a) = (netModel w₁ w₂).totalEffect .x .y a b
```

Proof: rewrite the clamped residual using `redundant_pathway_intervention`, rewrite the total effect, then `ring`.

Meaning: after blocking arm `m1`, the residual response plus the blocked arm's modeled share `w₁*(b-a)` reconstitutes the total effect in the additive two-pathway family. Cross-talk, saturation, or nonconstant weights invalidate this model.

## Verification evidence

Each theorem is accepted only when Lean exits successfully and reports only whitelisted axioms. The real kernel run records its proof source and dependencies in `theorem_registry`, and the audit metadata is included in the live backend snapshot. Unit tests use a fake runner only to exercise orchestration; they are not the verification evidence. The real verification is recorded in the development log and live workspace proof/derived entries.
